"""Application configuration and runtime settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

AnalyzerMode = Literal["offline", "online"]
LLMProvider = Literal["gemini", "groq", "openai", "ollama"]

DEFAULT_MODELS: dict[LLMProvider, str] = {
    "gemini": "gemini-2.0-flash",
    "groq": "llama-3.3-70b-versatile",
    "openai": "gpt-4o-mini",
    "ollama": "llama3.2",
}


@dataclass(slots=True)
class Settings:
    """Typed application settings loaded from environment variables."""

    app_name: str = "PulseLens AI"
    version: str = "1.0.0"
    max_upload_bytes: int = 100 * 1024 * 1024  # 100 MB
    max_upload_rows: int = 1_000_000  # Up to 10 lakh rows per upload
    max_preview_rows: int = 1000  # Preview rows sent to browser Explorer table
    max_llm_batch_rows: int = 50  # Use fast offline NLP above this batch size
    request_timeout_sec: float = 15.0
    default_mode: AnalyzerMode = "offline"
    default_provider: LLMProvider = "gemini"
    gemini_api_key: str = ""
    groq_api_key: str = ""
    openai_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings instance from environment variables."""
        raw_mode = os.getenv("PULSELENS_MODE", "offline").strip().lower()
        mode: AnalyzerMode = "online" if raw_mode == "online" else "offline"

        raw_provider = os.getenv("PULSELENS_PROVIDER", "gemini").strip().lower()
        provider: LLMProvider = (
            raw_provider  # type: ignore[assignment]
            if raw_provider in ("gemini", "groq", "openai", "ollama")
            else "gemini"
        )

        return cls(
            default_mode=mode,
            default_provider=provider,
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        )

    def api_key_for(self, provider: LLMProvider) -> str:
        """Return configured API key for the given provider."""
        if provider == "gemini":
            return self.gemini_api_key
        if provider == "groq":
            return self.groq_api_key
        if provider == "openai":
            return self.openai_api_key
        return ""

    def provider_configured(self, provider: LLMProvider) -> bool:
        """Check whether credentials exist for the provider."""
        if provider == "ollama":
            return bool(self.ollama_base_url)
        return bool(self.api_key_for(provider))
