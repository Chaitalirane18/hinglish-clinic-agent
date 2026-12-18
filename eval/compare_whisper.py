#!/usr/bin/env python
"""Compare Whisper `small` vs `medium` on the same audio and write eval/RESULTS.md.

Audio source, in order of preference:
  1. real recordings in eval/audio/*.{wav,mp3,webm,...} with matching .txt transcripts (see wer.py);
  2. otherwise SYNTHETIC audio: the first --n utterances from utterances.jsonl rendered by the ai-service /tts
     (a clean English-voice reading of Hinglish text; optimistic, NOT representative of real phone calls).

  python eval/compare_whisper.py [--ai-url http://localhost:8000] [--n 20] [--models small medium]
The ai-service must be running; the first request per model downloads its weights (small ~0.5 GB, medium ~1.5 GB).
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import pathlib
import statistics
import sys
import tempfile
import time

import httpx

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from wer import corpus_wer, find_pairs  # noqa: E402


def synthetic_pairs(ai_url: str, n: int, tmp: pathlib.Path) -> list[tuple[pathlib.Path, str]]:
    rows = [json.loads(line) for line in (HERE / "utterances.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = [r for i, r in enumerate(rows) if i % max(1, len(rows) // n) == 0][:n]
    out = []
    for r in rows:
        res = httpx.post(f"{ai_url}/tts", json={"text": r["text"]}, timeout=120)
        res.raise_for_status()
        p = tmp / f"utt{r['id']}.wav"
        p.write_bytes(base64.b64decode(res.json()["audio_base64"]))
        out.append((p, r["text"]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ai-url", default="http://localhost:8000")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--models", nargs="+", default=["small", "medium"])
    a = ap.parse_args()

    pairs = find_pairs(HERE / "audio")
    source = f"{len(pairs)} real recordings from eval/audio"
    tmpdir = tempfile.TemporaryDirectory()
    if not pairs:
        pairs = synthetic_pairs(a.ai_url, a.n, pathlib.Path(tmpdir.name))
        source = f"{len(pairs)} SYNTHETIC clips (Piper/pyttsx3 reading utterances.jsonl) - optimistic, not real calls"

    rows = []
    for model in a.models:
        pairs_out, lat = [], []
        for path, ref in pairs:
            t0 = time.perf_counter()
            with path.open("rb") as fh:
                r = httpx.post(f"{a.ai_url}/stt", params={"model": model}, files={"file": (path.name, fh)}, timeout=900)
            r.raise_for_status()
            lat.append((time.perf_counter() - t0) * 1000)
            pairs_out.append((ref, r.json()["text"]))
        lat_sorted = sorted(lat)
        rows.append((model, corpus_wer(pairs_out), statistics.median(lat), lat_sorted[min(len(lat) - 1, int(0.95 * len(lat)))]))
        print(f"{model}: WER={rows[-1][1]:.3f} p50={rows[-1][2]:.0f}ms")

    md = [
        "# Whisper model comparison",
        "",
        f"_Generated {dt.datetime.now().isoformat(timespec='seconds')} · audio: {source} · CPU, int8_",
        "",
        "| Model | Corpus WER | Latency p50 (ms) | Latency p95 (ms) |",
        "|---|---|---|---|",
        *[f"| {m} | {w * 100:.1f}% | {p50:.0f} | {p95:.0f} |" for m, w, p50, p95 in rows],
        "",
        "Latency includes upload and the (first-call) model load for the first clip, so p95 is inflated by cold start.",
        "WER is computed word-level after lower-casing and stripping punctuation (see `wer.py`).",
    ]
    (HERE / "RESULTS.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote", HERE / "RESULTS.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
