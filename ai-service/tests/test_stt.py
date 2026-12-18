from app import stt
from app.config import Settings


class SilentModel:
    def transcribe(self, *a, **k):
        raise ValueError("max() arg is an empty sequence")


class BrokenModel:
    def transcribe(self, *a, **k):
        raise ValueError("something else")


def test_silence_returns_empty_transcript(monkeypatch):
    monkeypatch.setattr(stt, "_get_model", lambda s, n=None: SilentModel())
    assert stt.transcribe(b"x", "a.wav", Settings()) == ("", "und", 0)


def test_other_errors_propagate(monkeypatch):
    import pytest

    monkeypatch.setattr(stt, "_get_model", lambda s, n=None: BrokenModel())
    with pytest.raises(ValueError):
        stt.transcribe(b"x", "a.wav", Settings())
