from __future__ import annotations

import json
from typing import Any

import httpx

from ..config import Settings
from ..schemas import Message, ToolCall
from .base import LLMResult, new_call_id


def to_openai_messages(system: str, messages: list[Message]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for m in messages:
        if m.role == "user":
            out.append({"role": "user", "content": m.content})
        elif m.role == "assistant":
            msg: dict[str, Any] = {"role": "assistant", "content": m.content or None}
            if m.tool_calls:
                msg["tool_calls"] = [
                    {
                        "id": tc.id or new_call_id(),
                        "type": "function",
                        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                    }
                    for tc in m.tool_calls
                ]
            out.append(msg)
        else:
            out.append({"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content})
    return out


def to_openai_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}}
        for t in tools
    ]


class OpenAICompatibleProvider:
    """Any server speaking the OpenAI chat-completions + tools protocol (OpenAI, vLLM, Ollama, LM Studio...)."""

    name = "openai"

    def __init__(self, settings: Settings) -> None:
        headers = {"Authorization": f"Bearer {settings.llm_api_key}"} if settings.llm_api_key else {}
        self._http = httpx.Client(base_url=settings.llm_base_url.rstrip("/"), headers=headers, timeout=settings.llm_timeout_s)
        self._model = settings.llm_model
        self._max_tokens = settings.llm_max_tokens

    def complete(self, system: str, messages: list[Message], tools: list[dict[str, Any]]) -> LLMResult:
        r = self._http.post(
            "/chat/completions",
            json={
                "model": self._model,
                "messages": to_openai_messages(system, messages),
                "tools": to_openai_tools(tools),
                "max_tokens": self._max_tokens,
                "temperature": 0.2,
            },
        )
        r.raise_for_status()
        msg = r.json()["choices"][0]["message"]
        result = LLMResult()
        for tc in msg.get("tool_calls") or []:
            raw = tc["function"].get("arguments") or "{}"
            try:
                args = json.loads(raw) if isinstance(raw, str) else dict(raw)
            except json.JSONDecodeError:
                args = {}
            result.tool_calls.append(ToolCall(id=tc.get("id") or new_call_id(), name=tc["function"]["name"], arguments=args))
        result.reply_text = "" if result.tool_calls else (msg.get("content") or "").strip()
        return result
