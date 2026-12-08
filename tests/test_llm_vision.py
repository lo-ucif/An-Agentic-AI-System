"""Phase 02 Step 3: Live LLM Vision capability test.

Run directly with:
    uv run python -m tests.test_llm_vision

Or run via pytest (skips automatically if .env or example screenshot is missing):
    uv run pytest tests/test_llm_vision.py
"""

from __future__ import annotations

from pathlib import Path

import pytest

from config.settings import ConfigurationError, get_settings
from services.image_service import ImageServiceError, find_example_screenshots
from services.llm_service import (
    LLMAuthenticationError,
    LLMConnectionError,
    LLMService,
    LLMServiceError,
    LLMVisionNotSupportedError,
)


def _missing_screenshot_instructions(examples_dir: Path) -> str:
    return (
        f"No example screenshot found in '{examples_dir}'.\n"
        "To run the Vision capability test:\n"
        f"1. Place a PNG, JPG, JPEG, WEBP, or GIF GUI screenshot inside '{examples_dir}'.\n"
        "   For example: data/examples/sample_ui.png\n"
        "2. Ensure OPENAI_MODEL in .env is a vision-capable model (e.g., gpt-4o or gpt-4o-mini).\n"
        "3. Re-run: uv run python -m tests.test_llm_vision"
    )


def run_vision_capability_check(screenshot_path: Path | None = None) -> str:
    """Load an example screenshot, send it to the Vision LLM, and print the response."""
    settings = get_settings()

    if screenshot_path is None:
        screenshots = find_example_screenshots(settings.examples_dir)
        if not screenshots:
            raise FileNotFoundError(_missing_screenshot_instructions(settings.examples_dir))
        screenshot_path = screenshots[0]

    service = LLMService(settings=settings)
    prompt = (
        "Inspect this graphical user interface screenshot and list the clearly "
        "visible interface elements (such as buttons, text fields, menus, icons, "
        "and labels). Do not guess or invent elements that are not visible."
    )
    response = service.analyze_image(screenshot_path, prompt)
    print(f"Model: {service.model_name}")
    print(f"Screenshot: {screenshot_path}")
    print(f"Vision Response:\n{response}")
    return response


def test_live_llm_vision_capability() -> None:
    """Verify that the configured model supports image input using a local screenshot."""
    try:
        settings = get_settings()
    except ConfigurationError as exc:
        pytest.skip(f"Skipping live Vision test: {exc}")

    screenshots = find_example_screenshots(settings.examples_dir)
    if not screenshots:
        pytest.skip(_missing_screenshot_instructions(settings.examples_dir))

    try:
        response = run_vision_capability_check(screenshots[0])
    except LLMVisionNotSupportedError as exc:
        pytest.fail(f"Selected model does not support Vision inputs: {exc}")
    except (
        ImageServiceError,
        LLMAuthenticationError,
        LLMConnectionError,
        LLMServiceError,
    ) as exc:
        pytest.fail(f"Live Vision test failed: {exc}")

    assert isinstance(response, str)
    assert len(response.strip()) > 0


if __name__ == "__main__":
    try:
        run_vision_capability_check()
    except ConfigurationError as exc:
        print(f"[CONFIGURATION ERROR] {exc}")
        raise SystemExit(1) from exc
    except FileNotFoundError as exc:
        print(f"[MISSING EXAMPLE SCREENSHOT]\n{exc}")
        raise SystemExit(1) from exc
    except LLMVisionNotSupportedError as exc:
        print(f"[VISION NOT SUPPORTED] {exc}")
        raise SystemExit(1) from exc
    except (
        ImageServiceError,
        LLMAuthenticationError,
        LLMConnectionError,
        LLMServiceError,
    ) as exc:
        print(f"[VISION TEST ERROR] {exc}")
        raise SystemExit(1) from exc
