from __future__ import annotations

import io
import logging
import os
import tempfile
import threading
import wave
from typing import Any

from .config import Settings

log = logging.getLogger("ai-service")
_lock = threading.Lock()
_voice: Any = None


class TtsUnavailable(RuntimeError):
    pass


def _piper(text: str, settings: Settings) -> bytes:
    global _voice
    from piper import PiperVoice  # type: ignore[import-not-found]

    model_path = os.path.join(settings.piper_model_dir, f"{settings.piper_voice}.onnx")
    if not os.path.exists(model_path):
        raise FileNotFoundError(model_path)
    with _lock:
        if _voice is None:
            _voice = PiperVoice.load(model_path)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            if hasattr(_voice, "synthesize_wav"):  # piper-tts >= 1.3
                _voice.synthesize_wav(text, wav)
            else:  # piper-tts 1.2
                _voice.synthesize(text, wav)
        return buf.getvalue()


def _pyttsx3(text: str) -> bytes:
    import pyttsx3  # type: ignore[import-not-found]

    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "out.wav")
        engine = pyttsx3.init()
        engine.save_to_file(text, path)
        engine.runAndWait()
        with open(path, "rb") as f:
            data = f.read()
    if not data:
        raise RuntimeError("pyttsx3 produced no audio")
    return data


def synthesize(text: str, settings: Settings) -> bytes:
    """Piper first (neural, offline); pyttsx3/espeak as a fallback. Raises TtsUnavailable if both fail."""
    try:
        return _piper(text, settings)
    except Exception as e:  # noqa: BLE001 - any failure falls back
        log.warning("piper TTS failed (%s); falling back to pyttsx3", e)
    try:
        return _pyttsx3(text)
    except Exception as e:  # noqa: BLE001
        raise TtsUnavailable(f"no TTS engine available: {e}") from e
