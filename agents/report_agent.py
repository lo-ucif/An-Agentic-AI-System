"""Phase 07: Report Agent for generating comprehensive structured usability reports."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from agents.base_agent import AgentExecutionError, BasePromptAgent
from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    EvaluationFinding,
    SeverityClassificationSummary,
    UsabilityReportOutput,
)
from schemas.perception import PerceptionOutput


def _extract_agent_findings(
    agent_outputs: Sequence[AgentEvaluationOutput],
    keyword: str,
) -> list[EvaluationFinding]:
    """Return findings from the specialist agent whose name matches keyword."""
    lowered = keyword.lower()
    collected: list[EvaluationFinding] = []
    for out in agent_outputs:
        if lowered in out.agent_name.lower():
            collected.extend(out.findings)
    return collected


def _build_ui_components_summary(perception: PerceptionOutput) -> dict[str, Any]:
    """Build a structured UI component summary from PerceptionOutput."""
    return {
        "apparent_domain": perception.apparent_domain,
        "theme_appearance": perception.theme_appearance,
        "layout_description": perception.layout_description,
        "visual_hierarchy": perception.visual_hierarchy,
        "counts": {
            "buttons": len(perception.buttons),
            "inputs": len(perception.inputs),
            "navigation": len(perception.navigation),
            "images": len(perception.images),
            "text_elements": len(perception.text_elements),
        },
        "buttons": [b.model_dump() for b in perception.buttons],
        "inputs": [i.model_dump() for i in perception.inputs],
        "navigation": [n.model_dump() for n in perception.navigation],
        "images": [img.model_dump() for img in perception.images],
        "text_elements": [t.model_dump() for t in perception.text_elements],
    }


class ReportAgent(BasePromptAgent):
    """Generates the final structured and Markdown usability evaluation report."""

    prompt_name = "report"
    agent_label = "Report Agent"

    def generate(
        self,
        perception: PerceptionOutput,
        agent_outputs: Sequence[AgentEvaluationOutput],
        evaluation: AggregatedEvaluationOutput,
        *,
        interaction_findings: Sequence[EvaluationFinding] | None = None,
        interaction_summary: dict[str, Any] | None = None,
    ) -> UsabilityReportOutput:
        """Generate a comprehensive structured usability report from validated outputs."""
        if not isinstance(perception, PerceptionOutput):
            raise AgentExecutionError("Report Agent requires a valid PerceptionOutput.")
        if not isinstance(evaluation, AggregatedEvaluationOutput):
            raise AgentExecutionError(
                "Report Agent requires a valid AggregatedEvaluationOutput."
            )

        self._logger.info("Report Agent generating final usability evaluation report.")

        payload: dict[str, Any] = {
            "perception": perception.model_dump(),
            "specialist_agent_outputs": [out.model_dump() for out in agent_outputs],
            "aggregated_evaluation": evaluation.model_dump(),
        }
        if interaction_summary is not None:
            payload["playwright_interaction"] = interaction_summary

        prompt = (
            "Generate a comprehensive Usability Evaluation Report covering: General Overview, "
            "UI Components, Usability Findings, Accessibility Findings, Consistency Findings, "
            "Heuristic Evaluation, Severity Classification, Recommendations, and Overall Score.\n\n"
            + json.dumps(payload, indent=2)
        )

        raw_report = self._invoke_structured(prompt, UsabilityReportOutput)

        validated = evaluation.validated_issues
        severity_summary = SeverityClassificationSummary(
            total_issues=len(validated),
            critical=sum(1 for f in validated if f.severity == "Critical"),
            high=sum(1 for f in validated if f.severity == "High"),
            medium=sum(1 for f in validated if f.severity == "Medium"),
            low=sum(1 for f in validated if f.severity == "Low"),
        )

        synced_executive = raw_report.executive_summary.model_copy(
            update={
                "overall_score": evaluation.overall_score,
                "classification": evaluation.classification,
                "total_issues": severity_summary.total_issues,
                "critical_issues": severity_summary.critical,
                "high_issues": severity_summary.high,
                "medium_issues": severity_summary.medium,
                "low_issues": severity_summary.low,
            }
        )

        enriched = raw_report.model_copy(
            update={
                "executive_summary": synced_executive,
                "general_overview": raw_report.general_overview
                or evaluation.general_evaluation,
                "ui_components": raw_report.ui_components
                or _build_ui_components_summary(perception),
                "usability_findings": raw_report.usability_findings
                or _extract_agent_findings(agent_outputs, "usability"),
                "accessibility_findings": raw_report.accessibility_findings
                or _extract_agent_findings(agent_outputs, "accessibility"),
                "consistency_findings": raw_report.consistency_findings
                or _extract_agent_findings(agent_outputs, "consistency"),
                "heuristic_evaluation": raw_report.heuristic_evaluation
                or _extract_agent_findings(agent_outputs, "heuristic"),
                "interaction_findings": list(interaction_findings)
                if interaction_findings is not None
                else raw_report.interaction_findings,
                "severity_classification": severity_summary,
                "recommendations": raw_report.recommendations
                or evaluation.recommendations,
                "overall_score": evaluation.overall_score,
                "classification": evaluation.classification,
            }
        )

        self._logger.info(
            "Report Agent completed '%s' (total_issues=%d, score=%d).",
            enriched.report_title,
            enriched.severity_classification.total_issues,
            enriched.overall_score,
        )
        return enriched
