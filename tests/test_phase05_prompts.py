"""Phase 05 validation tests for System Prompts under agents/prompts/."""

from __future__ import annotations

from pathlib import Path

import pytest

AGENTS_PROMPTS_DIR = Path(__file__).resolve().parent.parent / "agents" / "prompts"

EXPECTED_PHASE05_PROMPTS = (
    "perception.md",
    "usability.md",
    "accessibility.md",
    "consistency.md",
    "heuristic.md",
    "evaluation.md",
    "report.md",
)

REQUIRED_PHASE05_SECTIONS = (
    "## 1. Agent Identity and Role",
    "## 2. Main Objective",
    "## 3. Responsibilities",
    "## 4. Input Requirements",
    "## 5. Analysis Instructions",
    "## 6. Output Format",
    "## 7. Constraints and Limitations",
)


@pytest.mark.parametrize("filename", EXPECTED_PHASE05_PROMPTS)
def test_phase05_prompt_exists_and_contains_required_sections(filename: str) -> None:
    """Each Phase 05 agent prompt must exist in agents/prompts/ and define all 7 required sections."""
    prompt_path = AGENTS_PROMPTS_DIR / filename
    assert prompt_path.exists(), f"Missing Phase 05 prompt file: {prompt_path}"

    content = prompt_path.read_text(encoding="utf-8")
    assert len(content.strip()) > 300, f"Prompt file is unexpectedly short: {filename}"

    for section in REQUIRED_PHASE05_SECTIONS:
        assert section in content, f"{filename} is missing required section: {section}"


def test_phase05_prompts_are_distinct_and_non_monolithic() -> None:
    """All seven prompts must remain separated and distinct from each other."""
    contents = [
        (AGENTS_PROMPTS_DIR / name).read_text(encoding="utf-8")
        for name in EXPECTED_PHASE05_PROMPTS
    ]
    assert len(set(contents)) == len(EXPECTED_PHASE05_PROMPTS)
