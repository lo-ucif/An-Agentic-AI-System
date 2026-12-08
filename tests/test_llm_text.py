"""Phase 02 Step 2: Live LLM text communication test.

Run directly with:
    uv run python -m tests.test_llm_text

Or run via pytest (skips automatically if .env lacks a real API key):
    uv run pytest tests/test_llm_text.py
"""

from __future__ import annotations

import pytest

from config.settings import ConfigurationError, get_settings
from services.llm_service import (
    LLMAuthenticationError,
    LLMConnectionError,
    LLMService,
    LLMServiceError,
)


def run_text_communication_check() -> str:
    """Initialize the centralized LLM and send a simple live text prompt."""
    service = LLMService()
    prompt = (
        "Reply with one concise sentence confirming you are ready to assist "
        "with graphical user interface usability evaluation."
    )
    response = service.send_text(prompt)
    print(f"Model: {service.model_name}")
    print(f"Response: {response}")
    return response


def test_live_llm_text_communication() -> None:
    """Verify real API text communication using configured .env credentials."""
    try:
        get_settings()
    except ConfigurationError as exc:
        pytest.skip(f"Skipping live LLM text test: {exc}")

    try:
        response = run_text_communication_check()
    except (LLMAuthenticationError, LLMConnectionError, LLMServiceError) as exc:
        pytest.fail(f"Live LLM text communication failed: {exc}")

    assert isinstance(response, str)
    assert len(response.strip()) > 0


if __name__ == "__main__":
    try:
        run_text_communication_check()
    except ConfigurationError as exc:
        print(f"[CONFIGURATION ERROR] {exc}")
        raise SystemExit(1) from exc
    except LLMAuthenticationError as exc:
        print(f"[AUTHENTICATION ERROR] {exc}")
        raise SystemExit(1) from exc
    except LLMConnectionError as exc:
        print(f"[CONNECTION ERROR] {exc}")
        raise SystemExit(1) from exc
    except LLMServiceError as exc:
        print(f"[LLM API ERROR] {exc}")
        raise SystemExit(1) from exc
