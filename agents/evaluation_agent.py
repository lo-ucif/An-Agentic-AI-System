"""Phase 07: Evaluation Agent for cross-agent aggregation, validation, and explicit scoring."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from agents.base_agent import AgentExecutionError, BasePromptAgent
from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    EvaluationFinding,
    ScoreClassification,
)
from schemas.perception import PerceptionOutput

# Explicit severity penalty weights subtracted from a baseline of 100.
SEVERITY_PENALTIES: dict[str, float] = {
    "Critical": 25.0,
    "High": 15.0,
    "Medium": 7.0,
    "Low": 2.0,
}


def classify_score(score: int) -> ScoreClassification:
    """Map an integer usability score (0-100) to its classification label."""
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 50:
        return "Medium"
    return "Poor"


def compute_usability_score(
    findings: Sequence[EvaluationFinding],
) -> tuple[int, ScoreClassification, dict[str, int]]:
    """Compute an explicit, reproducible usability score (0-100) from validated findings.

    Methodology:
    - Baseline score = 100.
    - Rejected findings incur 0 penalty.
    - Verified findings incur full severity penalty (Critical=25, High=15, Medium=7, Low=2).
    - Possible Issue / Unverified findings incur 50% of their severity penalty.
    - Final score is rounded to the nearest integer and clamped to [0, 100].
    """
    counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    total_penalty = 0.0

    for finding in findings:
        if finding.verification_status == "Rejected":
            continue
        severity = finding.severity
        counts[severity] = counts.get(severity, 0) + 1
        base_penalty = SEVERITY_PENALTIES.get(severity, 0.0)
        weight = 1.0 if finding.verification_status == "Verified" else 0.5
        total_penalty += base_penalty * weight

    score = max(0, min(100, int(round(100.0 - total_penalty))))
    return score, classify_score(score), counts


class EvaluationAgent(BasePromptAgent):
    """Aggregates specialist findings, removes duplicates, and computes usability score."""

    prompt_name = "evaluation"
    agent_label = "Evaluation Agent"

    def aggregate(
        self,
        perception: PerceptionOutput,
        agent_outputs: Sequence[AgentEvaluationOutput],
        *,
        interaction_data: dict[str, Any] | None = None,
    ) -> AggregatedEvaluationOutput:
        """Validate, deduplicate, and score findings across specialist and interaction inputs."""
        if not isinstance(perception, PerceptionOutput):
            raise AgentExecutionError("Evaluation Agent requires a valid PerceptionOutput.")
        if not agent_outputs:
            raise AgentExecutionError(
                "Evaluation Agent requires at least one specialist AgentEvaluationOutput."
            )

        self._logger.info(
            "Evaluation Agent aggregating outputs from %d specialist agents.",
            len(agent_outputs),
        )

        payload: dict[str, Any] = {
            "perception": perception.model_dump(),
            "specialist_agent_outputs": [out.model_dump() for out in agent_outputs],
            "scoring_methodology": {
                "baseline": 100,
                "severity_penalties": SEVERITY_PENALTIES,
                "verified_weight": 1.0,
                "possible_or_unverified_weight": 0.5,
                "thresholds": {"Excellent": ">=90", "Good": "75-89", "Medium": "50-74", "Poor": "<50"},
            },
        }
        if interaction_data is not None:
            payload["playwright_interaction"] = interaction_data

        prompt = (
            "Aggregate, deduplicate, and validate the specialist findings (and any Playwright "
            "interaction behavioral findings if provided) against PerceptionOutput. "
            "Apply the explicit scoring_methodology to derive overall_score and classification.\n\n"
            + json.dumps(payload, indent=2)
        )

        raw_result = self._invoke_structured(prompt, AggregatedEvaluationOutput)
        computed_score, computed_classification, _ = compute_usability_score(
            raw_result.validated_issues
        )

        result = raw_result.model_copy(
            update={
                "overall_score": computed_score,
                "classification": computed_classification,
            }
        )
        self._logger.info(
            "Evaluation Agent completed: score=%d (%s), validated_issues=%d",
            result.overall_score,
            result.classification,
            len(result.validated_issues),
        )
        return result
