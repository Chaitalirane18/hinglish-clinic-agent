# Evaluation

| File | What it does |
|---|---|
| `build_utterances.py` → `utterances.jsonl` | 100 author-written Hinglish/English utterances with expected intent + slots (reference "today" = Fri 2026-12-18) |
| `run_eval.py` | `--baseline`: deterministic normaliser only. Default: LLM intent/slot accuracy via `ai-service /nlu`, plus 20 scripted voice conversations through the whole stack, with p50/p95 latency for STT/LLM/TTS/total |
| `compare_whisper.py` | `small` vs `medium` WER + latency → `RESULTS.md` |
| `wer.py` | WER library/CLI for `eval/audio/<name>.wav` + `<name>.txt` pairs |
| `conversations.py` | the 20 scripted conversations (14 book, 3 reschedule, 3 cancel) |

Needs `pip install httpx` (use `ai-service/.venv`). Run with the stack up: `make eval`.
