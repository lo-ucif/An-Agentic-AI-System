"""Unit tests for centralized configuration and Pydantic finding schemas."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from config.settings import ConfigurationError, load_settings
from services.schemas import UsabilityFinding, UsabilityFindingList


def test_load_settings_rejects_missing_api_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing OPENAI_API_KEY should raise ConfigurationError."""
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o")
    env_file = tmp_path / ".env"
    env_file.write_text("", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="OPENAI_API_KEY"):
        load_settings(env_file=env_file)


def test_load_settings_rejects_placeholder_values(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Placeholder values from .env.example should be rejected."""
    monkeypatch.setenv("OPENAI_API_KEY", "your_api_key_here")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o")
    env_file = tmp_path / ".env"
    env_file.write_text("", encoding="utf-8")

    with pytest.raises(ConfigurationError, match="placeholder"):
        load_settings(env_file=env_file)


def test_load_settings_accepts_valid_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Valid environment variables should populate Settings correctly."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-valid-key-12345")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("OPENAI_TEMPERATURE", "0.2")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("", encoding="utf-8")

    settings = load_settings(env_file=env_file)
    assert settings.openai_api_key.get_secret_value() == "sk-test-valid-key-12345"
    assert settings.openai_model == "gpt-4o-mini"
    assert settings.openai_temperature == pytest.approx(0.2)
    assert settings.openai_base_url is None


def test_usability_finding_schema_valid() -> None:
    """Valid UsabilityFinding and UsabilityFindingList instances should validate."""
    finding = UsabilityFinding(
        issue_id="ACC-001",
        title="Missing accessible label on icon button",
        description="The search icon button has no visible text label.",
        evidence="Top-right header shows magnifying glass icon without text label.",
        severity="Medium",
        recommendation="Add a clear visible label or descriptive accessible aria-label.",
        confidence="High",
        verification_status="Possible Issue",
    )
    report = UsabilityFindingList(findings=[finding])
    assert len(report.findings) == 1
    assert report.findings[0].severity == "Medium"


def test_usability_finding_schema_rejects_invalid_severity() -> None:
    """Severity must strictly be High, Medium, or Low."""
    with pytest.raises(ValidationError):
        UsabilityFinding(
            issue_id="HEU-001",
            title="Unclear error message",
            description="Error message does not explain how to recover.",
            evidence="Screenshot shows generic 'Error 500' banner.",
            severity="Critical",  # type: ignore[arg-type]
            recommendation="Provide actionable recovery instructions.",
            confidence="Medium",
            verification_status="Verified",
        )
