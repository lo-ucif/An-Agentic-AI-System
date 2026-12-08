"""Centralized configuration management for the Usability AI Agent project."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, SecretStr, ValidationError, field_validator

BASE_DIR = Path(__file__).resolve().parent.parent

_PLACEHOLDER_VALUES = {
    "your_api_key_here",
    "your_vision_model_here",
    "changeme",
    "replace_me",
}


class ConfigurationError(ValueError):
    """Raised when required application configuration is missing or invalid."""


class Settings(BaseModel):
    """Application settings loaded from environment variables."""

    openai_api_key: SecretStr = Field(..., description="API key for the LLM provider.")
    openai_model: str = Field(..., description="Vision-capable LLM model identifier.")
    openai_temperature: float = Field(
        default=0.0,
        ge=0.0,
        le=2.0,
        description="Sampling temperature for LLM responses.",
    )
    openai_base_url: str | None = Field(
        default=None,
        description="Optional custom OpenAI-compatible API base URL.",
    )

    base_dir: Path = Field(default=BASE_DIR)
    prompts_dir: Path = Field(default=BASE_DIR / "config" / "prompts")
    reports_dir: Path = Field(default=BASE_DIR / "reports")
    examples_dir: Path = Field(default=BASE_DIR / "data" / "examples")

    @field_validator("openai_api_key")
    @classmethod
    def validate_api_key(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value().strip()
        if not raw or raw.lower() in _PLACEHOLDER_VALUES:
            raise ConfigurationError(
                "OPENAI_API_KEY is missing or still set to a placeholder value. "
                "Set a valid API key in your .env file."
            )
        return SecretStr(raw)

    @field_validator("openai_model")
    @classmethod
    def validate_model(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or cleaned.lower() in _PLACEHOLDER_VALUES:
            raise ConfigurationError(
                "OPENAI_MODEL is missing or still set to a placeholder value. "
                "Set a vision-capable model name in your .env file."
            )
        return cleaned

    @field_validator("openai_base_url")
    @classmethod
    def validate_base_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


def load_settings(env_file: Path | None = None) -> Settings:
    """Load and validate application settings from environment variables."""
    target_env = env_file if env_file is not None else BASE_DIR / ".env"
    if target_env.exists():
        load_dotenv(dotenv_path=target_env, override=False)

    raw_api_key = os.getenv("OPENAI_API_KEY", "").strip()
    raw_model = os.getenv("OPENAI_MODEL", "").strip()
    raw_temperature = os.getenv("OPENAI_TEMPERATURE", "0.0").strip()
    raw_base_url = os.getenv("OPENAI_BASE_URL")

    if not raw_api_key:
        raise ConfigurationError(
            "Missing required environment variable: OPENAI_API_KEY. "
            "Copy .env.example to .env and configure your API key."
        )
    if not raw_model:
        raise ConfigurationError(
            "Missing required environment variable: OPENAI_MODEL. "
            "Set OPENAI_MODEL to a vision-capable model in your .env file."
        )

    try:
        temperature = float(raw_temperature) if raw_temperature else 0.0
    except ValueError as exc:
        raise ConfigurationError(
            f"Invalid OPENAI_TEMPERATURE value '{raw_temperature}': expected a float."
        ) from exc

    try:
        return Settings(
            openai_api_key=SecretStr(raw_api_key),
            openai_model=raw_model,
            openai_temperature=temperature,
            openai_base_url=raw_base_url,
        )
    except ValidationError as exc:
        raise ConfigurationError(str(exc)) from exc


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached centralized application settings."""
    return load_settings()


def reset_settings_cache() -> None:
    """Clear the cached settings instance (primarily for testing)."""
    get_settings.cache_clear()
