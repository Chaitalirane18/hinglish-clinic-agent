#!/usr/bin/env python
"""Word error rate. Library: wer(ref, hyp). CLI: transcribes every audio file in eval/audio that has a matching
.txt reference (via the running ai-service /stt) and prints per-file and corpus WER.

  python eval/wer.py [--audio-dir eval/audio] [--ai-url http://localhost:8000] [--model small]
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

AUDIO_EXT = {".wav", ".mp3", ".webm", ".m4a", ".ogg", ".flac", ".mp4"}


def normalise(text: str) -> list[str]:
    t = text.lower()
    t = re.sub(r"[^\w\sऀ-ॿ]", " ", t)  # drop punctuation, keep Devanagari
    return t.split()


def edit_distance(a: list[str], b: list[str]) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def wer(reference: str, hypothesis: str) -> float:
    """(substitutions + deletions + insertions) / reference words. 0.0 = perfect; may exceed 1.0."""
    ref, hyp = normalise(reference), normalise(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    return edit_distance(ref, hyp) / len(ref)


def corpus_wer(pairs: list[tuple[str, str]]) -> float:
    errors = sum(edit_distance(normalise(r), normalise(h)) for r, h in pairs)
    words = sum(len(normalise(r)) for r, _ in pairs)
    return errors / words if words else 0.0


def find_pairs(audio_dir: pathlib.Path) -> list[tuple[pathlib.Path, str]]:
    out = []
    for f in sorted(audio_dir.iterdir()) if audio_dir.exists() else []:
        if f.suffix.lower() in AUDIO_EXT and f.with_suffix(".txt").exists():
            out.append((f, f.with_suffix(".txt").read_text(encoding="utf-8").strip()))
    return out


def transcribe(ai_url: str, path: pathlib.Path, model: str | None = None) -> str:
    import httpx

    with path.open("rb") as fh:
        r = httpx.post(f"{ai_url}/stt", params={"model": model} if model else None, files={"file": (path.name, fh)}, timeout=300)
    r.raise_for_status()
    return r.json()["text"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio-dir", default=str(pathlib.Path(__file__).with_name("audio")))
    ap.add_argument("--ai-url", default="http://localhost:8000")
    ap.add_argument("--model", default=None)
    a = ap.parse_args()
    pairs = find_pairs(pathlib.Path(a.audio_dir))
    if not pairs:
        print(f"No audio+.txt pairs found in {a.audio_dir}. Put e.g. call1.wav and call1.txt there.")
        return 1
    results = []
    for path, ref in pairs:
        hyp = transcribe(a.ai_url, path, a.model)
        results.append((ref, hyp))
        print(f"{path.name:30s} WER={wer(ref, hyp):.3f}\n   ref: {ref}\n   hyp: {hyp}")
    print(f"\nCorpus WER over {len(results)} files: {corpus_wer(results):.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
