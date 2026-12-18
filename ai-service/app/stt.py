from __future__ import annotations

import os
import tempfile
import threading
from typing import Any

from .config import Settings

_lock = threading.Lock()
_model: Any = None
_model_name: str | None = None


def _get_model(settings: Settings, name: str | None = None) -> Any:
    """Lazy singleton so the service starts fast and tests never download a model."""
    global _model, _model_name
    wanted = name or settings.whisper_model
    with _lock:
        if _model is None or _model_name != wanted:
            from faster_whisper import WhisperModel

            _model = WhisperModel(wanted, device="cpu", compute_type=settings.whisper_compute_type)
            _model_name = wanted
        return _model


# A Roman-script Hinglish prompt nudges Whisper to output "kal shaam 5 baje" instead of Devanagari.
HINGLISH_PROMPT = "Namaste, mujhe kal shaam 5 baje doctor ke saath appointment book karni hai. Haan, theek hai."


def transcribe(data: bytes, filename: str, settings: Settings, model_name: str | None = None) -> tuple[str, str, int]:
    """Returns (text, language, audio_duration_ms)."""
    suffix = os.path.splitext(filename or "")[1] or ".webm"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(data)
        path = f.name
    try:
        model = _get_model(settings, model_name)
        try:
            segments, info = model.transcribe(
                path,
                language=settings.whisper_language or None,
                beam_size=1,
                vad_filter=True,
                initial_prompt=HINGLISH_PROMPT,
            )
            text = " ".join(s.text.strip() for s in segments).strip()
        except ValueError as e:
            # faster-whisper 1.0.x raises "max() arg is an empty sequence" when VAD removes ALL audio (pure silence).
            if "empty sequence" not in str(e):
                raise
            return "", "und", 0
        return text, info.language, int(info.duration * 1000)
    finally:
        os.unlink(path)
