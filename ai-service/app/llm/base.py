from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from ..schemas import Message, ToolCall


@dataclass
class LLMResult:
    reply_text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLMProvider(Protocol):
    name: str

    def complete(self, system: str, messages: list[Message], tools: list[dict[str, Any]]) -> LLMResult: ...


def new_call_id() -> str:
    return "call_" + uuid.uuid4().hex[:16]
