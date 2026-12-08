"""Phase 07: Report Agent for generating comprehensive usability evaluation reports."""

from __future__ import annotations

import json
from collections.abc import Sequence

from agents.base_agent import AgentExecutionError, BasePromptAgent
from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    UsabilityReportOutput,
)
from schemas.perception import PerceptionOutput


class ReportAgent(BasePromptAgent):
    """Generates the final structured and Markdown usability evaluation report."""

    prompt_name = "report"
    agent_label = "Report Agent"

    def generate(
        self,
        perception: PerceptionOutput,
        agent_outputs: Sequence[AgentEvaluationOutput],
        evaluation: AggregatedEvaluationOutput,
    ) -> UsabilityReportOutput:
        """Generate a comprehensive usability report strictly from validated outputs."""
        if not isinstance(perception, PerceptionOutput):
            raise AgentExecutionError("Report Agent requires a valid PerceptionOutput.")
        if not isinstance(evaluation, AggregatedEvaluationOutput):
            raise AgentExecutionError(
                "Report Agent requires a valid AggregatedEvaluationOutput."
            )

        self._logger.info("Report Agent generating final usability evaluation report.")

        payload = {
            "perception": perception.model_dump(),
            "specialist_agent_outputs": [out.model_dump() for out in agent_outputs],
            "aggregated_evaluation": evaluation.model_dump(),
        }
        prompt = (
            "Generate a comprehensive Usability Evaluation Report preserving all validated "
            "scores, issue counts, severities, and evidence from aggregated_evaluation.\n\n"
            + json.dumps(payload, indent=2)
        )

        report = self._invoke_structured(prompt, UsabilityReportOutput)
        self._logger.info(
            "Report Agent completed '%s' (total_issues=%d, score=%d).",
            report.report_title,
            report.executive_summary.total_issues,
            report.executive_summary.overall_score,
        )
        return report
