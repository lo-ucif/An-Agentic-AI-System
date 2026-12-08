"""Phase 07: Consistency Agent for lexical, styling, and standards evaluation."""

from __future__ import annotations

from agents.base_agent import BaseSpecialistAgent


class ConsistencyAgent(BaseSpecialistAgent):
    """Evaluates terminology uniformity, visual styling consistency, and UI conventions."""

    prompt_name = "consistency"
    agent_label = "Consistency Agent"
    focus_instruction = (
        "Focus on label/terminology consistency, uniform button and input styling, "
        "alignment/grouping homogeneity, and semantic color consistency."
    )
