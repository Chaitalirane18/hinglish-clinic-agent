from __future__ import annotations

import base64
import logging
import threading
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI, File, HTTPException, Response, UploadFile
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from . import stt as stt_module
from . import tts as tts_module
from .config import Settings, get_settings
from .hinglish_datetime import IST, normalise, resolve_today
from .llm import LLMProvider, build_provider
from .metrics import REQUESTS, timed
from . import nlu as nlu_module
from .prompts import build_system_prompt
from .schemas import AgentRequest, AgentResponse, Message, SttResponse, ToolCall, TtsRequest, TtsResponse
from .tools import sanitize_arguments, tool_specs

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
def _warm_up() -> None:
    """Download/load Whisper and the TTS voice in the background so the first call is not slow
    (the backend would otherwise time out on the cold start and speak the apology message)."""
    log = logging.getLogger("ai-service")
    settings = get_settings()
    try:
        with timed("warmup_stt", model=settings.whisper_model):
            stt_module._get_model(settings)
        with timed("warmup_tts"):
            tts_module.synthesize("Namaste", settings)
    except Exception as e:  # noqa: BLE001 - the service stays up; endpoints report their own errors
        log.warning("model warm-up failed: %s", e)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if get_settings().preload_models:
        threading.Thread(target=_warm_up, daemon=True, name="warmup").start()
    yield


app = FastAPI(title="Hinglish Clinic AI Service", version="1.0.0", lifespan=lifespan)

_provider: LLMProvider | None = None
CLINIC_NAME = "Sunrise Family Clinic"
ALLOWED_WHISPER_MODELS = {"tiny", "base", "small", "medium", "large-v3"}  # ?model= is used by eval/compare_whisper.py


def get_provider(settings: Annotated[Settings, Depends(get_settings)]) -> LLMProvider:
    global _provider
    if _provider is None:
        _provider = build_provider(settings)
    return _provider


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/stt", response_model=SttResponse)
def stt(settings: Annotated[Settings, Depends(get_settings)], file: UploadFile = File(...), model: str | None = None) -> SttResponse:
    if model is not None and model not in ALLOWED_WHISPER_MODELS:
        raise HTTPException(400, f"model must be one of {sorted(ALLOWED_WHISPER_MODELS)}")
    data = file.file.read()
    if not data:
        raise HTTPException(400, "empty audio")
    try:
        with timed("stt", bytes=len(data)):
            text, language, duration_ms = stt_module.transcribe(data, file.filename or "audio.webm", settings, model)
    except Exception as e:  # noqa: BLE001
        REQUESTS.labels("stt", "error").inc()
        logging.getLogger("ai-service").exception("stt failed")
        raise HTTPException(502, f"speech recognition failed: {e}") from e
    REQUESTS.labels("stt", "ok").inc()
    return SttResponse(text=text, language=language, duration_ms=duration_ms)


def _annotate_user_text(text: str, today_iso: str) -> str:
    """Append the deterministic date/time parse so the LLM never has to do calendar arithmetic."""
    n = normalise(text, today_iso)
    parts = [f"date={n.date}" if n.date else "", f"time={n.time}" if n.time else ""]
    hint = ", ".join(p for p in parts if p)
    return f"{text}\n\n[normaliser hint: {hint}]" if hint else text


@app.post("/agent", response_model=AgentResponse)
def agent(req: AgentRequest, provider: Annotated[LLMProvider, Depends(get_provider)]) -> AgentResponse:
    today_iso = req.today_iso or datetime.now(IST).date().isoformat()
    system = build_system_prompt(resolve_today(today_iso), CLINIC_NAME)
    messages: list[Message] = list(req.history)
    if req.user_text.strip():
        messages.append(Message(role="user", content=_annotate_user_text(req.user_text.strip(), today_iso)))
    if not messages:
        raise HTTPException(400, "no conversation to respond to")
    try:
        with timed("llm", provider=provider.name, turns=len(messages)):
            result = provider.complete(system, messages, tool_specs(req.tools))
    except Exception as e:  # noqa: BLE001
        REQUESTS.labels("agent", "error").inc()
        logging.getLogger("ai-service").exception("llm failed")
        raise HTTPException(502, f"LLM call failed: {e}") from e
    calls = [ToolCall(id=c.id, name=c.name, arguments=sanitize_arguments(c.name, c.arguments, today_iso)) for c in result.tool_calls]
    REQUESTS.labels("agent", "ok").inc()
    return AgentResponse(reply_text=result.reply_text, tool_calls=calls)


@app.post("/tts", response_model=TtsResponse)
def tts(req: TtsRequest, settings: Annotated[Settings, Depends(get_settings)]) -> TtsResponse:
    try:
        with timed("tts", chars=len(req.text)):
            wav = tts_module.synthesize(req.text, settings)
    except tts_module.TtsUnavailable as e:
        REQUESTS.labels("tts", "error").inc()
        raise HTTPException(503, str(e)) from e
    REQUESTS.labels("tts", "ok").inc()
    return TtsResponse(audio_base64=base64.b64encode(wav).decode("ascii"), mime="audio/wav")


@app.post("/nlu", response_model=nlu_module.NluResponse)
def nlu(req: nlu_module.NluRequest, provider: Annotated[LLMProvider, Depends(get_provider)]) -> nlu_module.NluResponse:
    """Intent + slot extraction for offline evaluation (not used on the call path)."""
    today_iso = req.today_iso or datetime.now(IST).date().isoformat()
    try:
        with timed("nlu", provider=provider.name):
            return nlu_module.extract(provider, req.text, today_iso)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"LLM call failed: {e}") from e
