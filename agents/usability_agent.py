"""Phase 07: Usability Agent for task-flow, clarity, and workload evaluation."""

from __future__ import annotations

from agents.base_agent import BaseSpecialistAgent


class UsabilityAgent(BaseSpecialistAgent):
    """Evaluates functional task flow, guidance, learnability, and user workload."""

    prompt_name = "usability"
    agent_label = "Usability Agent"
    focus_instruction = (
        "Focus on task clarity, form guidance, cognitive workload, error-prevention cues, "
        "and primary action visibility."
    )
