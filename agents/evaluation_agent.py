"""Phase 07: Evaluation Agent for cross-agent aggregation, validation, and scoring."""

from __future__ import annotations

import json
from collections.abc import Sequence

from agents.base_agent import AgentExecutionError, BasePromptAgent
from schemas.evaluation import AgentEvaluationOutput, AggregatedEvaluationOutput
from schemas.perception import PerceptionOutput


class EvaluationAgent(BasePromptAgent):
    """Aggregates specialist findings, removes duplicates, and computes usability score."""

    prompt_name = "evaluation"
    agent_label = "Evaluation Agent"

    def aggregate(
        self,
        perception: PerceptionOutput,
        agent_outputs: Sequence[AgentEvaluationOutput],
    ) -> AggregatedEvaluationOutput:
        """Validate, deduplicate, and score findings across specialist agents."""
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

        payload = {
            "perception": perception.model_dump(),
            "specialist_agent_outputs": [out.model_dump() for out in agent_outputs],
        }
        prompt = (
            "Aggregate, deduplicate, and validate the specialist findings below against "
            "the PerceptionOutput inventory. Derive an objective overall_score (0-100) and "
            "classification consistent with the validated findings.\n\n"
            + json.dumps(payload, indent=2)
        )

        result = self._invoke_structured(prompt, AggregatedEvaluationOutput)
        self._logger.info(
            "Evaluation Agent completed: score=%d (%s), validated_issues=%d",
            result.overall_score,
            result.classification,
            len(result.validated_issues),
        )
        return result
