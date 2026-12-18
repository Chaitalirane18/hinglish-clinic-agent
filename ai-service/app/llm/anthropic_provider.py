from __future__ import annotations

from typing import Any

from ..config import Settings
from ..schemas import Message, ToolCall
from .base import LLMResult, new_call_id


def to_anthropic_messages(messages: list[Message]) -> list[dict[str, Any]]:
    """Convert our history to Anthropic format. Consecutive same-role turns are merged; tool results become
    `tool_result` blocks inside a user turn."""
    out: list[dict[str, Any]] = []

    def push(role: str, blocks: list[dict[str, Any]]) -> None:
        if out and out[-1]["role"] == role:
            out[-1]["content"].extend(blocks)
        else:
            out.append({"role": role, "content": list(blocks)})

    for m in messages:
        if m.role == "user":
            if m.content:
                push("user", [{"type": "text", "text": m.content}])
        elif m.role == "assistant":
            blocks: list[dict[str, Any]] = []
            if m.content:
                blocks.append({"type": "text", "text": m.content})
            for tc in m.tool_calls or []:
                blocks.append({"type": "tool_use", "id": tc.id or new_call_id(), "name": tc.name, "input": tc.arguments})
            if blocks:
                push("assistant", blocks)
        else:  # tool
            push("user", [{"type": "tool_result", "tool_use_id": m.tool_call_id, "content": m.content}])
    return out


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, settings: Settings) -> None:
        import anthropic  # lazy: only needed when this provider is selected

        self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=settings.llm_timeout_s)
        self._model = settings.anthropic_model
        self._max_tokens = settings.llm_max_tokens

    def complete(self, system: str, messages: list[Message], tools: list[dict[str, Any]]) -> LLMResult:
        resp = self._client.messages.create(
            model=self._model,
            max_tokens=self._max_tokens,
            system=system,
            tools=tools,
            messages=to_anthropic_messages(messages),
        )
        result = LLMResult()
        texts: list[str] = []
        for block in resp.content:
            if block.type == "text":
                texts.append(block.text)
            elif block.type == "tool_use":
                result.tool_calls.append(ToolCall(id=block.id, name=block.name, arguments=dict(block.input)))
        # Text that accompanies a tool call is dropped: the real reply is generated after the tool result.
        result.reply_text = "" if result.tool_calls else " ".join(texts).strip()
        return result
