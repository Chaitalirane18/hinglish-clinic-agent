from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_provider: str = "anthropic"  # "anthropic" | "openai"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"
    llm_base_url: str = "http://localhost:11434/v1"  # any OpenAI-compatible server (vLLM, Ollama, ...)
    llm_api_key: str = ""
    llm_model: str = "llama3.1"
    llm_timeout_s: float = 20.0
    llm_max_tokens: int = 400

    whisper_model: str = "small"
    whisper_compute_type: str = "int8"
    whisper_language: str = ""  # empty = auto-detect

    preload_models: bool = True  # load Whisper (and download it if needed) in the background at startup

    piper_voice: str = "en_US-lessac-medium"
    piper_model_dir: str = "/models/piper"


@lru_cache
def get_settings() -> Settings:
    return Settings()
