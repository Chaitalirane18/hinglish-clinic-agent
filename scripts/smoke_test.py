#!/usr/bin/env python
"""End-to-end smoke test against a running `docker compose up` stack. Needs only httpx.

It does NOT need an LLM key: the voice step sends a short silent WAV, which exercises
backend -> ai-service /stt -> /tts and the graceful-degradation path.

  python scripts/smoke_test.py            (API_URL, AI_URL, ADMIN_EMAIL, ADMIN_PASSWORD override defaults)
"""
from __future__ import annotations

import datetime as dt
import io
import os
import struct
import sys
import wave

import httpx

API = os.getenv("API_URL", "http://localhost:8080")
AI = os.getenv("AI_URL", "http://localhost:8000")
fails = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global fails
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")
    fails += 0 if ok else 1


def silent_wav(seconds: float = 1.0, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<h", 0) * int(rate * seconds))
    return buf.getvalue()


def main() -> int:
    c = httpx.Client(base_url=API, timeout=180)
    check("backend health", c.get("/actuator/health").status_code == 200)
    check("ai-service health", httpx.get(f"{AI}/health", timeout=10).json().get("status") == "ok")
    check("unauthenticated API is 401", c.get("/api/doctors").status_code == 401)

    r = c.post("/api/auth/login", json={"email": os.getenv("ADMIN_EMAIL", "admin@clinic.local"), "password": os.getenv("ADMIN_PASSWORD", "Admin@123")})
    check("login", r.status_code == 200)
    c.headers["Authorization"] = f"Bearer {r.json()['token']}"

    doctors = c.get("/api/doctors").json()
    patients = c.get("/api/patients").json()
    check("seed data (2 doctors, 5 patients)", len(doctors) >= 2 and len(patients) >= 5)
    doc, pat = doctors[0]["id"], patients[0]["id"]

    day = dt.date.today() + dt.timedelta(days=30)
    while day.weekday() == 6:
        day += dt.timedelta(days=1)
    slots = c.get("/api/availability", params={"doctorId": doc, "date": day.isoformat()}).json()
    check("availability returns slots", len(slots) >= 10, f"({len(slots)} slots)")
    start = slots[0]["startsAt"]

    a = c.post("/api/appointments", json={"doctorId": doc, "patientId": pat, "startsAt": start})
    check("book appointment -> 201", a.status_code == 201)
    dup = c.post("/api/appointments", json={"doctorId": doc, "patientId": patients[1]["id"], "startsAt": start})
    check("double booking -> 409", dup.status_code == 409, dup.text[:80])
    appt = a.json()["id"]
    check("cancel -> 200", c.delete(f"/api/appointments/{appt}").status_code == 200)
    check("cancel again -> 422", c.delete(f"/api/appointments/{appt}").status_code == 422)
    sunday = day + dt.timedelta(days=(6 - day.weekday()) % 7)
    sun = c.post("/api/appointments", json={"doctorId": doc, "patientId": pat, "startsAt": f"{sunday}T05:00:00Z"})
    check("Sunday booking rejected -> 422", sun.status_code == 422)

    s = c.post("/api/voice/sessions")
    check("start voice session", s.status_code == 201)
    sid = s.json()["sessionId"]
    t = c.post(f"/api/voice/sessions/{sid}/turn", files={"audio": ("silence.wav", silent_wav(), "audio/wav")})
    check("voice turn answers (STT -> reply)", t.status_code == 200 and bool(t.json().get("replyText")), t.text[:100])
    check("voice turn has timings", "timings" in t.json())
    check("end session", c.post(f"/api/voice/sessions/{sid}/end").status_code == 200)
    check("session detail has events", len(c.get(f"/api/voice/sessions/{sid}").json()["events"]) >= 1)
    check("analytics summary", c.get("/api/analytics/summary").status_code == 200)
    check("prometheus (backend)", "voice_stage" in c.get("/actuator/prometheus").text or "http_server_requests" in c.get("/actuator/prometheus").text)
    check("prometheus (ai-service)", "ai_stage_seconds" in httpx.get(f"{AI}/metrics", timeout=10).text)
    print(f"\n{'ALL PASSED' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
