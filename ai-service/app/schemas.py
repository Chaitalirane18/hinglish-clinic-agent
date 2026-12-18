from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ToolCall(BaseModel):
    id: str | None = None
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class Message(BaseModel):
    role: Literal["user", "assistant", "tool"]
    content: str = ""
    tool_calls: list[ToolCall] | None = None
    tool_call_id: str | None = None
    name: str | None = None


class AgentRequest(BaseModel):
    history: list[Message] = Field(default_factory=list)
    user_text: str = ""
    today_iso: str | None = None
    tools: list[str] | None = None  # names of enabled tools; None = all


class AgentResponse(BaseModel):
    reply_text: str
    tool_calls: list[ToolCall] = Field(default_factory=list)


class SttResponse(BaseModel):
    text: str
    language: str
    duration_ms: int


class TtsRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class TtsResponse(BaseModel):
    audio_base64: str
    mime: str = "audio/wav"
