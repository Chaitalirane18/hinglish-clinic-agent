from __future__ import annotations

from ..config import Settings
from .base import LLMProvider, LLMResult


def build_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider.lower() == "openai":
        from .openai_provider import OpenAICompatibleProvider

        return OpenAICompatibleProvider(settings)
    if settings.llm_provider.lower() == "rules" or not settings.anthropic_api_key:
        import logging

        logging.getLogger("ai-service").warning("No LLM configured: using the offline rule-based agent (set ANTHROPIC_API_KEY or LLM_PROVIDER=openai)")
        from .rules_provider import RulesProvider

        return RulesProvider()
    from .anthropic_provider import AnthropicProvider

    return AnthropicProvider(settings)


__all__ = ["LLMProvider", "LLMResult", "build_provider"]
