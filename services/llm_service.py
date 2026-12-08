"""Centralized LangChain LLM service for text, vision, and structured outputs."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, TypeVar

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    RateLimitError,
)
from pydantic import BaseModel

from config.settings import Settings, get_settings
from services.image_service import load_image_as_data_url

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class LLMServiceError(Exception):
    """Base exception for errors raised by the LLM service."""


class LLMAuthenticationError(LLMServiceError):
    """Raised when the LLM provider rejects the configured API key."""


class LLMConnectionError(LLMServiceError):
    """Raised when the LLM API cannot be reached or times out."""


class LLMVisionNotSupportedError(LLMServiceError):
    """Raised when the configured model rejects image/multimodal inputs."""


class LLMService:
    """Reusable wrapper managing a single centralized ChatOpenAI client."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings if settings is not None else get_settings()
        self._client: ChatOpenAI | None = None

    @property
    def model_name(self) -> str:
        """Return the configured model name."""
        return self._settings.openai_model

    def get_client(self) -> ChatOpenAI:
        """Return the shared ChatOpenAI instance, initializing it once."""
        if self._client is None:
            client_kwargs: dict[str, Any] = {
                "api_key": self._settings.openai_api_key.get_secret_value(),
                "model": self._settings.openai_model,
                "temperature": self._settings.openai_temperature,
            }
            if self._settings.openai_base_url:
                client_kwargs["base_url"] = self._settings.openai_base_url

            self._client = ChatOpenAI(**client_kwargs)
        return self._client

    def send_text(self, prompt: str, system_prompt: str | None = None) -> str:
        """Send a text prompt to the configured LLM and return its text response."""
        messages: list[BaseMessage] = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))

        response = self._invoke_safely(self.get_client(), messages, is_vision=False)
        return self._extract_text(response)

    def analyze_image(
        self,
        image_path: str | Path,
        prompt: str,
        system_prompt: str | None = None,
    ) -> str:
        """Send a local screenshot and prompt to the configured Vision-capable LLM."""
        data_url, _ = load_image_as_data_url(image_path)

        messages: list[BaseMessage] = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))

        messages.append(
            HumanMessage(
                content=[
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ]
            )
        )

        response = self._invoke_safely(self.get_client(), messages, is_vision=True)
        return self._extract_text(response)

    def with_structured_output(self, schema: type[SchemaT]) -> Any:
        """Return a runnable configured to output the given Pydantic schema."""
        return self.get_client().with_structured_output(schema)

    def send_structured(
        self,
        prompt: str,
        schema: type[SchemaT],
        system_prompt: str | None = None,
    ) -> SchemaT:
        """Invoke the LLM and parse the response into the given Pydantic model."""
        messages: list[BaseMessage] = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))

        structured_llm = self.with_structured_output(schema)
        result = self._invoke_safely(structured_llm, messages, is_vision=False)
        if isinstance(result, dict):
            return schema.model_validate(result)
        if not isinstance(result, schema):
            raise LLMServiceError(
                f"Expected structured output of type {schema.__name__}, "
                f"received {type(result).__name__}."
            )
        return result

    def analyze_image_structured(
        self,
        image_path: str | Path,
        prompt: str,
        schema: type[SchemaT],
        system_prompt: str | None = None,
    ) -> SchemaT:
        """Send a screenshot + prompt to a Vision LLM and parse into a Pydantic schema."""
        data_url, _ = load_image_as_data_url(image_path)

        messages: list[BaseMessage] = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))

        messages.append(
            HumanMessage(
                content=[
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ]
            )
        )

        structured_llm = self.with_structured_output(schema)
        result = self._invoke_safely(structured_llm, messages, is_vision=True)
        if isinstance(result, dict):
            return schema.model_validate(result)
        if not isinstance(result, schema):
            raise LLMServiceError(
                f"Expected structured output of type {schema.__name__}, "
                f"received {type(result).__name__}."
            )
        return result

    def _invoke_safely(
        self,
        runnable: Any,
        messages: list[BaseMessage],
        *,
        is_vision: bool,
    ) -> Any:
        """Execute an LLM call with consistent error translation."""
        try:
            return runnable.invoke(messages)
        except AuthenticationError as exc:
            raise LLMAuthenticationError(
                "Authentication failed: check OPENAI_API_KEY in your .env file."
            ) from exc
        except (APIConnectionError, APITimeoutError) as exc:
            raise LLMConnectionError(
                f"Failed to connect to the LLM API: {exc}"
            ) from exc
        except RateLimitError as exc:
            raise LLMServiceError(
                f"LLM API rate limit or quota exceeded: {exc}"
            ) from exc
        except (BadRequestError, NotFoundError) as exc:
            message = str(exc)
            if is_vision and any(
                hint in message.lower()
                for hint in ("image", "vision", "multimodal", "content", "unsupported")
            ):
                raise LLMVisionNotSupportedError(
                    f"Configured model '{self.model_name}' may not support image inputs: {message}"
                ) from exc
            raise LLMServiceError(f"LLM API request error: {message}") from exc
        except APIError as exc:
            raise LLMServiceError(f"LLM API error: {exc}") from exc
        except Exception as exc:
            raise LLMServiceError(f"Unexpected LLM invocation error: {exc}") from exc

    @staticmethod
    def _extract_text(response: Any) -> str:
        """Extract plain text from a LangChain AIMessage response."""
        content = getattr(response, "content", response)
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict) and item.get("type") == "text":
                    parts.append(str(item.get("text", "")))
            return "\n".join(part for part in parts if part).strip()
        return str(content)


@lru_cache(maxsize=1)
def get_llm_service() -> LLMService:
    """Return the shared singleton LLMService instance."""
    return LLMService()


def reset_llm_service_cache() -> None:
    """Clear the cached LLMService instance (primarily for testing)."""
    get_llm_service.cache_clear()
