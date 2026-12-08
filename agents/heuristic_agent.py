"""Phase 07: Heuristic Evaluation Agent for Nielsen's 10 Usability Heuristics."""

from __future__ import annotations

from agents.base_agent import BaseSpecialistAgent


class HeuristicEvaluationAgent(BaseSpecialistAgent):
    """Evaluates the interface systematically against Nielsen's 10 Usability Heuristics."""

    prompt_name = "heuristic"
    agent_label = "Heuristic Evaluation Agent"
    focus_instruction = (
        "Evaluate against Nielsen's 10 Usability Heuristics (H1-H10) and cite the exact "
        "heuristic number in each finding."
    )
