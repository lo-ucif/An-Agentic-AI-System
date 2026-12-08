"""Verification tests for the seven independent agent System Prompt files."""

from __future__ import annotations

from pathlib import Path

import pytest

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "config" / "prompts"

EXPECTED_PROMPT_FILES = (
    "perception.md",
    "layout.md",
    "accessibility.md",
    "heuristic.md",
    "interaction.md",
    "recommendation.md",
    "validation.md",
)

REQUIRED_SECTIONS = (
    "## 1. Agent Identity",
    "## 2. Main Objective",
    "## 3. Scope of Responsibility",
    "## 4. Input Description",
    "## 5. Tasks",
    "## 6. Evaluation Rules",
    "## 7. Restrictions and Limitations",
    "## 8. Evidence Requirements",
    "## 9. Output Format",
    "## 10. Confidence Guidelines",
)


@pytest.mark.parametrize("filename", EXPECTED_PROMPT_FILES)
def test_prompt_file_exists_and_has_required_sections(filename: str) -> None:
    """Each agent prompt must exist independently and include all 10 required sections."""
    prompt_path = PROMPTS_DIR / filename
    assert prompt_path.exists(), f"Missing system prompt file: {prompt_path}"

    content = prompt_path.read_text(encoding="utf-8")
    assert len(content.strip()) > 200, f"Prompt file appears unexpectedly empty: {filename}"

    for section in REQUIRED_SECTIONS:
        assert section in content, f"{filename} is missing required section: {section}"
