#!/usr/bin/env python
"""Evaluation harness.

  python eval/run_eval.py --baseline            # deterministic date/time normaliser only (no services needed)
  python eval/run_eval.py                       # NLU intent/slot accuracy (needs ai-service + LLM) and
                                                # 20 scripted voice conversations (needs the full stack)
  python eval/run_eval.py --skip-conversations  # only NLU accuracy

Environment: AI_URL (default http://localhost:8000), API_URL (http://localhost:8080), ADMIN_EMAIL, ADMIN_PASSWORD.
Writes eval/results/latest.json and latest.md.
"""
from __future__ import annotations

import argparse
import base64
import collections
import datetime as dt
import json
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "ai-service"))

from conversations import build  # noqa: E402


def load_utterances() -> list[dict]:
    return [json.loads(line) for line in (HERE / "utterances.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]


def percentile(values: list[float], p: float) -> float:
    if not values:
        return float("nan")
    s = sorted(values)
    return s[max(0, min(len(s) - 1, int(round(p / 100 * len(s) + 0.5)) - 1))]


def doctor_key(text: str) -> str | None:
    t = text.lower()
    if any(w in t for w in ("sharma", "physician", "general")):
        return "sharma"
    if any(w in t for w in ("mehta", "derma", "skin")):
        return "mehta"
    return None


def slot_ok(key: str, expected, got) -> bool:
    if got is None:
        return False
    if key == "doctor":
        return doctor_key(str(got)) == expected
    if key == "phone":
        return "".join(c for c in str(got) if c.isdigit())[-10:] == expected
    if key == "patient_name":
        return str(got).strip().casefold() == str(expected).casefold()
    return str(got).strip().casefold() == str(expected).casefold()


def score(utterances: list[dict], predict, score_intent: bool, only_slots: tuple[str, ...] | None = None) -> dict:
    intent_hits = collections.Counter()
    intent_tot = collections.Counter()
    slot_hits = collections.Counter()
    slot_tot = collections.Counter()
    errors = []
    for u in utterances:
        try:
            intent, slots = predict(u)
        except Exception as e:  # noqa: BLE001
            intent, slots = None, {}
            errors.append(f"#{u['id']}: {e}")
        if score_intent:
            intent_tot[u["intent"]] += 1
            intent_hits[u["intent"]] += intent == u["intent"]
        for k, v in u["slots"].items():
            if only_slots and k not in only_slots:
                continue
            slot_tot[k] += 1
            ok = slot_ok(k, v, slots.get(k))
            slot_hits[k] += ok
            if not ok and len(errors) < 40:
                errors.append(f"#{u['id']} {u['text']!r}: slot {k} expected {v!r} got {slots.get(k)!r}")
    rate = lambda h, t: (sum(h.values()) / sum(t.values())) if sum(t.values()) else float("nan")  # noqa: E731
    return {
        "intent_accuracy": rate(intent_hits, intent_tot) if score_intent else None,
        "intent_by_class": {k: intent_hits[k] / intent_tot[k] for k in intent_tot} if score_intent else None,
        "slot_accuracy": rate(slot_hits, slot_tot),
        "slot_by_key": {k: slot_hits[k] / slot_tot[k] for k in slot_tot},
        "slots_scored": sum(slot_tot.values()),
        "mismatches": errors,
    }


def run_baseline(utterances: list[dict]) -> dict:
    from app.hinglish_datetime import normalise

    def predict(u):
        n = normalise(u["text"], u["today_iso"])
        return None, {"date": n.date, "time": n.time}

    return score(utterances, predict, score_intent=False, only_slots=("date", "time"))


def run_nlu(utterances: list[dict], ai_url: str) -> dict:
    import httpx

    client = httpx.Client(base_url=ai_url, timeout=60)

    def predict(u):
        r = client.post("/nlu", json={"text": u["text"], "today_iso": u["today_iso"]})
        r.raise_for_status()
        j = r.json()
        return j["intent"], j["slots"]

    return score(utterances, predict, score_intent=True)


def run_conversations(api_url: str, ai_url: str, email: str, password: str) -> dict:
    import httpx

    api = httpx.Client(base_url=api_url, timeout=120)
    ai = httpx.Client(base_url=ai_url, timeout=120)
    tok = api.post("/api/auth/login", json={"email": email, "password": password}).raise_for_status().json()["token"]
    api.headers["Authorization"] = f"Bearer {tok}"
    doctors = {doctor_key(d["name"]): d["id"] for d in api.get("/api/doctors").json()}
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
    convs = build(today)
    stage = collections.defaultdict(list)
    results = []

    def instant(date: str, hhmm: str) -> str:
        return dt.datetime.fromisoformat(f"{date}T{hhmm}:00+05:30").astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")

    for c in convs:
        patient = api.post("/api/patients", json={"name": c.name, "phone": c.phone}).raise_for_status().json()
        appt_id = None
        if c.setup:
            r = api.post("/api/appointments", json={"doctorId": doctors[c.doctor_key], "patientId": patient["id"],
                                                    "startsAt": instant(c.setup["date"], c.setup["time"])})
            if r.status_code != 201:
                results.append({"id": c.id, "kind": c.kind, "success": False, "reason": f"setup failed {r.status_code} {r.text[:120]}"})
                continue
            appt_id = r.json()["id"]
        sid = api.post("/api/voice/sessions").raise_for_status().json()["sessionId"]
        outcome = None
        try:
            for text in c.turns:
                tts = ai.post("/tts", json={"text": text}).raise_for_status().json()
                wav = base64.b64decode(tts["audio_base64"])
                turn = api.post(f"/api/voice/sessions/{sid}/turn", files={"audio": ("turn.wav", wav, "audio/wav")}).raise_for_status().json()
                for k, v in (turn.get("timings") or {}).items():
                    stage[k].append(v)
                outcome = turn.get("sessionOutcome")
                if outcome == c.expect_outcome:
                    break
        finally:
            api.post(f"/api/voice/sessions/{sid}/end")
        day = api.get("/api/appointments", params={"date": c.date.isoformat(), "doctorId": doctors[c.doctor_key]}).json()
        if c.kind == "book":
            ok = any(a["patientPhone"].endswith(c.phone[-10:]) and a["status"] == "BOOKED" and a["source"] == "VOICE"
                     and instant(c.date.isoformat(), c.time) == a["startsAt"].replace(".000Z", "Z") for a in day)
        elif c.kind == "reschedule":
            ok = any(a["id"] == appt_id and a["status"] == "BOOKED" and instant(c.date.isoformat(), c.time) == a["startsAt"].replace(".000Z", "Z") for a in day)
        else:
            ok = any(a["id"] == appt_id and a["status"] == "CANCELLED" for a in day)
        results.append({"id": c.id, "kind": c.kind, "success": ok, "outcome": outcome})
    ok_n = sum(r["success"] for r in results)
    lat = {k: {"p50": percentile(v, 50), "p95": percentile(v, 95), "n": len(v)} for k, v in stage.items()}
    return {"conversations": len(results), "successes": ok_n, "success_rate": ok_n / len(results) if results else float("nan"),
            "by_kind": {k: f"{sum(r['success'] for r in results if r['kind'] == k)}/{sum(r['kind'] == k for r in results)}" for k in ("book", "reschedule", "cancel")},
            "latency_ms": lat, "details": results}


def fmt(x) -> str:
    return "n/a" if x is None or x != x else f"{x * 100:.1f}%"


def to_markdown(res: dict) -> str:
    L = ["| Metric | Value |", "|---|---|"]
    if "baseline" in res:
        b = res["baseline"]
        L += [f"| Normaliser date/time slot accuracy ({b['slots_scored']} slots, no LLM) | {fmt(b['slot_accuracy'])} |"]
    if "nlu" in res:
        n = res["nlu"]
        L += [f"| Intent accuracy (100 utterances) | {fmt(n['intent_accuracy'])} |", f"| Slot accuracy ({n['slots_scored']} slots) | {fmt(n['slot_accuracy'])} |"]
    if "conversations" in res:
        c = res["conversations"]
        L += [f"| Booking success, scripted conversations | {c['successes']}/{c['conversations']} ({fmt(c['success_rate'])}) |"]
        for k, v in c["latency_ms"].items():
            L += [f"| Latency {k} p50 / p95 (ms) | {v['p50']:.0f} / {v['p95']:.0f} (n={v['n']}) |"]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true", help="only the deterministic normaliser on date/time slots")
    ap.add_argument("--skip-nlu", action="store_true")
    ap.add_argument("--skip-conversations", action="store_true")
    ap.add_argument("--ai-url", default=os.getenv("AI_URL", "http://localhost:8000"))
    ap.add_argument("--api-url", default=os.getenv("API_URL", "http://localhost:8080"))
    a = ap.parse_args()
    utt = load_utterances()
    res: dict = {"generated_at": dt.datetime.now().isoformat(timespec="seconds"), "utterances": len(utt)}
    res["baseline"] = run_baseline(utt)
    if not a.baseline:
        if not a.skip_nlu:
            res["nlu"] = run_nlu(utt, a.ai_url)
        if not a.skip_conversations:
            res["conversations"] = run_conversations(a.api_url, a.ai_url, os.getenv("ADMIN_EMAIL", "admin@clinic.local"), os.getenv("ADMIN_PASSWORD", "Admin@123"))
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / "latest.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    md = to_markdown(res)
    (out / "latest.md").write_text(md + "\n", encoding="utf-8")
    print(md)
    for m in res["baseline"]["mismatches"][:15]:
        print("  baseline mismatch:", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
