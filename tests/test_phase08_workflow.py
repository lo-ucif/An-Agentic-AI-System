"""Phase 08 tests for LangGraph orchestration, parallel state reducers, and graceful failure handling."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from agents.accessibility_agent import AccessibilityAgent
from agents.consistency_agent import ConsistencyAgent
from agents.evaluation_agent import EvaluationAgent
from agents.heuristic_agent import HeuristicEvaluationAgent
from agents.perception_agent import PerceptionAgent
from agents.report_agent import ReportAgent
from agents.usability_agent import UsabilityAgent
from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    EvaluationFinding,
    ExecutiveSummary,
    UsabilityReportOutput,
)
from schemas.perception import PerceptionOutput
from services.llm_service import LLMServiceError
from workflows.usability_workflow import (
    UsabilityWorkflowError,
    build_usability_workflow,
    run_usability_workflow,
)

REAL_SAMPLE_SCREENSHOT = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "examples"
    / "login-page-example-elearning-website.png"
)


class _SelectiveFailingStubLLM:
    """Stub LLM that can intentionally fail for selected specialist agents."""

    def __init__(self, failing_headers: set[str] | None = None) -> None:
        self.failing_headers = failing_headers or set()
        self.execution_order: list[str] = []

    def analyze_image_structured(
        self,
        image_path: str | Path,
        prompt: str,
        schema: type[PerceptionOutput],
        system_prompt: str | None = None,
    ) -> PerceptionOutput:
        self.execution_order.append("perception")
        return PerceptionOutput(
            screen_summary="Login screen",
            apparent_domain="E-learning",
            theme_appearance="light",
            layout_description="Centered card",
            visual_hierarchy="Heading then primary button",
        )

    def send_structured(
        self,
        prompt: str,
        schema: type[Any],
        system_prompt: str | None = None,
    ) -> Any:
        header = (system_prompt or "").splitlines()[0] if system_prompt else ""
        for failing in self.failing_headers:
            if failing in header:
                self.execution_order.append(f"fail:{failing}")
                raise LLMServiceError(f"Simulated failure for {failing}")

        if schema is AgentEvaluationOutput:
            self.execution_order.append(f"specialist:{header}")
            return AgentEvaluationOutput(
                agent_name=header.replace("# ", "").replace(" System Prompt", ""),
                summary="Completed evaluation",
                findings=[
                    EvaluationFinding(
                        issue_id="TST-1",
                        title="Minor spacing note",
                        description="Observation",
                        evidence="PerceptionOutput",
                        severity="Low",
                        recommendation="Adjust spacing",
                        confidence="Medium",
                        verification_status="Possible Issue",
                    )
                ],
            )
        if schema is AggregatedEvaluationOutput:
            self.execution_order.append("evaluation")
            return AggregatedEvaluationOutput(
                overall_score=99,
                classification="Excellent",
                general_evaluation="Aggregated successfully.",
                validated_issues=[
                    EvaluationFinding(
                        issue_id="VAL-1",
                        title="Minor spacing note",
                        description="Observation",
                        evidence="PerceptionOutput",
                        severity="Low",
                        recommendation="Adjust spacing",
                        confidence="Medium",
                        verification_status="Possible Issue",
                    )
                ],
                recommendations=[],
            )
        if schema is UsabilityReportOutput:
            self.execution_order.append("report")
            return UsabilityReportOutput(
                executive_summary=ExecutiveSummary(
                    overall_score=99,
                    classification="Excellent",
                    general_evaluation="Aggregated successfully.",
                    total_issues=1,
                    critical_issues=0,
                    high_issues=0,
                    medium_issues=0,
                    low_issues=1,
                ),
                final_conclusion="Workflow completed.",
                markdown_report="# Report",
            )
        raise AssertionError(f"Unexpected schema: {schema}")


def test_phase08_parallel_reducers_and_barrier_order() -> None:
    """All 4 parallel branches must complete before evaluation and preserve statuses."""
    stub = _SelectiveFailingStubLLM()
    compiled = build_usability_workflow(
        perception_agent=PerceptionAgent(llm_service=stub),  # type: ignore[arg-type]
        usability_agent=UsabilityAgent(llm_service=stub),  # type: ignore[arg-type]
        accessibility_agent=AccessibilityAgent(llm_service=stub),  # type: ignore[arg-type]
        consistency_agent=ConsistencyAgent(llm_service=stub),  # type: ignore[arg-type]
        heuristic_agent=HeuristicEvaluationAgent(llm_service=stub),  # type: ignore[arg-type]
        evaluation_agent=EvaluationAgent(llm_service=stub),  # type: ignore[arg-type]
        report_agent=ReportAgent(llm_service=stub),  # type: ignore[arg-type]
    )

    state = run_usability_workflow(REAL_SAMPLE_SCREENSHOT, compiled_graph=compiled)
    assert state["errors"] == []
    assert state["agent_statuses"] == {
        "perception": "Completed",
        "usability": "Completed",
        "accessibility": "Completed",
        "consistency": "Completed",
        "heuristic": "Completed",
        "evaluation": "Completed",
        "report": "Completed",
    }
    assert stub.execution_order[0] == "perception"
    assert stub.execution_order[-2:] == ["evaluation", "report"]
    assert state["report"].executive_summary.overall_score == state["evaluation"].overall_score


def test_phase08_graceful_partial_agent_failure() -> None:
    """A single failed specialist agent must be recorded gracefully without crashing workflow."""
    stub = _SelectiveFailingStubLLM(failing_headers={"Consistency Agent", "Accessibility Agent"})
    compiled = build_usability_workflow(
        perception_agent=PerceptionAgent(llm_service=stub),  # type: ignore[arg-type]
        usability_agent=UsabilityAgent(llm_service=stub),  # type: ignore[arg-type]
        accessibility_agent=AccessibilityAgent(llm_service=stub),  # type: ignore[arg-type]
        consistency_agent=ConsistencyAgent(llm_service=stub),  # type: ignore[arg-type]
        heuristic_agent=HeuristicEvaluationAgent(llm_service=stub),  # type: ignore[arg-type]
        evaluation_agent=EvaluationAgent(llm_service=stub),  # type: ignore[arg-type]
        report_agent=ReportAgent(llm_service=stub),  # type: ignore[arg-type]
    )

    state = run_usability_workflow(REAL_SAMPLE_SCREENSHOT, compiled_graph=compiled)
    assert len(state["errors"]) == 2
    assert state["agent_statuses"]["accessibility"] == "Failed"
    assert state["agent_statuses"]["consistency"] == "Failed"
    assert state["agent_statuses"]["usability"] == "Completed"
    assert state["agent_statuses"]["heuristic"] == "Completed"
    assert state["agent_statuses"]["evaluation"] == "Completed"
    assert state["agent_statuses"]["report"] == "Completed"
    assert state["report"].overall_score == 99


def test_phase08_fails_cleanly_if_all_specialists_fail() -> None:
    """If every specialist agent fails, Evaluation stage must raise UsabilityWorkflowError."""
    stub = _SelectiveFailingStubLLM(
        failing_headers={
            "Usability Agent",
            "Accessibility Agent",
            "Consistency Agent",
            "Heuristic Evaluation Agent",
        }
    )
    compiled = build_usability_workflow(
        perception_agent=PerceptionAgent(llm_service=stub),  # type: ignore[arg-type]
        usability_agent=UsabilityAgent(llm_service=stub),  # type: ignore[arg-type]
        accessibility_agent=AccessibilityAgent(llm_service=stub),  # type: ignore[arg-type]
        consistency_agent=ConsistencyAgent(llm_service=stub),  # type: ignore[arg-type]
        heuristic_agent=HeuristicEvaluationAgent(llm_service=stub),  # type: ignore[arg-type]
        evaluation_agent=EvaluationAgent(llm_service=stub),  # type: ignore[arg-type]
        report_agent=ReportAgent(llm_service=stub),  # type: ignore[arg-type]
    )

    with pytest.raises(UsabilityWorkflowError, match="all specialist evaluation agents failed"):
        run_usability_workflow(REAL_SAMPLE_SCREENSHOT, compiled_graph=compiled)
