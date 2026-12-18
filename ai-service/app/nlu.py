"""One-shot intent + slot extraction. NOT on the live call path: it exists so eval/run_eval.py can score the
LLM + deterministic normaliser combination (intent accuracy, slot accuracy) with a single call per utterance."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from .hinglish_datetime import coerce_date, coerce_time, normalise
from .llm.base import LLMProvider
from .schemas import Message

INTENTS = ["book", "reschedule", "cancel", "ask_timings", "ask_fees", "ask_location", "unclear"]

NLU_SYSTEM = """You classify one utterance a caller said to a clinic receptionist (Hinglish or English).
Always call record_intent exactly once. intent is one of: book, reschedule, cancel, ask_timings, ask_fees,
ask_location, unclear (greetings, chit-chat, medical questions, or anything not about the clinic's services).
Fill only slots the caller actually stated. date/time may be given as the caller said them; a
[normaliser hint] after the utterance contains reliable ISO date / 24h time - prefer it.
TODAY is {today}."""

RECORD_INTENT = {
    "name": "record_intent",
    "description": "Record the caller's intent and any slots they stated.",
    "input_schema": {
        "type": "object",
        "properties": {
            "intent": {"type": "string", "enum": INTENTS},
            "doctor": {"type": "string"},
            "date": {"type": "string"},
            "time": {"type": "string"},
            "patient_name": {"type": "string"},
            "phone": {"type": "string"},
            "topic": {"type": "string", "enum": ["timings", "fees", "location"]},
        },
        "required": ["intent"],
        "additionalProperties": False,
    },
}


class NluRequest(BaseModel):
    text: str
    today_iso: str | None = None


class NluResponse(BaseModel):
    intent: str
    slots: dict[str, Any] = Field(default_factory=dict)


def extract(provider: LLMProvider, text: str, today_iso: str) -> NluResponse:
    n = normalise(text, today_iso)
    hint = ", ".join(x for x in (f"date={n.date}" if n.date else "", f"time={n.time}" if n.time else "") if x)
    content = f"{text}\n\n[normaliser hint: {hint}]" if hint else text
    result = provider.complete(NLU_SYSTEM.format(today=today_iso), [Message(role="user", content=content)], [RECORD_INTENT])
    call = next((c for c in result.tool_calls if c.name == "record_intent"), None)
    if call is None:
        return NluResponse(intent="unclear")
    args = dict(call.arguments)
    intent = args.pop("intent", "unclear")
    if intent not in INTENTS:
        intent = "unclear"
    slots = {k: v for k, v in args.items() if v not in (None, "")}
    if isinstance(slots.get("date"), str):
        slots["date"] = coerce_date(slots["date"], today_iso)
    if isinstance(slots.get("time"), str):
        slots["time"] = coerce_time(slots["time"])
    return NluResponse(intent=intent, slots=slots)
