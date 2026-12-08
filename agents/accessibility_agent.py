"""Phase 07: Accessibility Agent for inclusive design and contrast/label evaluation."""

from __future__ import annotations

from agents.base_agent import BaseSpecialistAgent


class AccessibilityAgent(BaseSpecialistAgent):
    """Evaluates readability, non-color cues, label completeness, and inclusive barriers."""

    prompt_name = "accessibility"
    agent_label = "Accessibility Agent"
    focus_instruction = (
        "Focus on text legibility, apparent contrast concerns (never fabricate exact ratios "
        "without measurements), color-only indicators, icon-only/unlabelled controls, and inclusive barriers."
    )
