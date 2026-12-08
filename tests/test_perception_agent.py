"""Phase 06 tests for PerceptionAgent (offline validation + real screenshot checks)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from agents.perception_agent import PerceptionAgent, PerceptionAgentError
from config.settings import ConfigurationError, get_settings
from schemas.perception import DetectedComponent, PerceptionOutput
from services.llm_service import LLMVisionNotSupportedError

REAL_SAMPLE_SCREENSHOT = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "examples"
    / "login-page-example-elearning-website.png"
)


class _StubVisionLLMService:
    """Deterministic stub mimicking LLMService.analyze_image_structured for offline tests."""

    def __init__(self, response: PerceptionOutput | Exception) -> None:
        self.response = response
        self.calls: list[dict[str, Any]] = []

    def analyze_image_structured(
        self,
        image_path: str | Path,
        prompt: str,
        schema: type[PerceptionOutput],
        system_prompt: str | None = None,
    ) -> PerceptionOutput:
        self.calls.append(
            {
                "image_path": Path(image_path),
                "prompt": prompt,
                "schema": schema,
                "system_prompt": system_prompt,
            }
        )
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def test_perception_agent_rejects_invalid_and_missing_images(tmp_path: Path) -> None:
    """Invalid, missing, or corrupted screenshots must raise PerceptionAgentError before LLM call."""
    stub = _StubVisionLLMService(
        PerceptionOutput(
            screen_summary="Unused",
            layout_description="Unused",
            visual_hierarchy="Unused",
        )
    )
    agent = PerceptionAgent(llm_service=stub)  # type: ignore[arg-type]

    with pytest.raises(PerceptionAgentError, match="Invalid screenshot input"):
        agent.analyze(tmp_path / "missing.png")

    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"corrupted-not-png")
    with pytest.raises(PerceptionAgentError, match="Invalid screenshot input"):
        agent.analyze(corrupt)

    assert len(stub.calls) == 0


def test_perception_agent_processes_real_screenshot_and_validates_schema() -> None:
    """PerceptionAgent should validate real screenshot metadata and return structured PerceptionOutput."""
    assert REAL_SAMPLE_SCREENSHOT.exists(), (
        f"Expected real screenshot missing: {REAL_SAMPLE_SCREENSHOT}"
    )

    sample_output = PerceptionOutput(
        screen_summary="E-learning website login card with email, password, and sign-in controls.",
        apparent_domain="E-learning website",
        theme_appearance="light",
        layout_description="Centered single-card login form over a clean light background.",
        visual_hierarchy="Primary heading and blue Sign In button draw primary visual focus.",
        dominant_colors=["#FFFFFF", "#F8FAFC", "#1D4ED8"],
        buttons=[
            DetectedComponent(
                element_id="BTN-001",
                component_type="button",
                label="Sign in",
                region="Center card bottom",
            )
        ],
        inputs=[
            DetectedComponent(
                element_id="INP-001",
                component_type="input",
                label="Email address",
                region="Center card upper form",
            )
        ],
        navigation=[],
        images=[
            DetectedComponent(
                element_id="IMG-001",
                component_type="logo",
                label="InsideBox",
                region="Top-left of login card",
            )
        ],
        text_elements=[
            DetectedComponent(
                element_id="TXT-001",
                component_type="heading",
                label="Welcome back",
                region="Center card header",
            )
        ],
    )
    stub = _StubVisionLLMService(sample_output)
    agent = PerceptionAgent(llm_service=stub)  # type: ignore[arg-type]

    result = agent.analyze(REAL_SAMPLE_SCREENSHOT)
    assert isinstance(result, PerceptionOutput)
    assert result.apparent_domain == "E-learning website"
    assert len(result.buttons) == 1
    assert len(result.inputs) == 1
    assert len(stub.calls) == 1
    assert "login-page-example-elearning-website.png" in stub.calls[0]["prompt"]
    assert "Perception Agent" in (stub.calls[0]["system_prompt"] or "")


def test_perception_agent_propagates_llm_vision_errors() -> None:
    """LLM/Vision errors must surface cleanly as PerceptionAgentError."""
    stub = _StubVisionLLMService(
        LLMVisionNotSupportedError("Configured model does not support images")
    )
    agent = PerceptionAgent(llm_service=stub)  # type: ignore[arg-type]

    with pytest.raises(PerceptionAgentError, match="Perception analysis failed"):
        agent.analyze(REAL_SAMPLE_SCREENSHOT)


def test_perception_agent_live_with_real_screenshot() -> None:
    """Live Vision test on data/examples/login-page-example-elearning-website.png when .env is configured."""
    try:
        get_settings()
    except ConfigurationError as exc:
        pytest.skip(f"Skipping live Vision PerceptionAgent test: {exc}")

    agent = PerceptionAgent()
    output = agent.analyze(REAL_SAMPLE_SCREENSHOT)
    assert isinstance(output, PerceptionOutput)
    assert len(output.screen_summary.strip()) > 0
    assert (
        len(output.buttons)
        + len(output.inputs)
        + len(output.navigation)
        + len(output.images)
        + len(output.text_elements)
    ) > 0
