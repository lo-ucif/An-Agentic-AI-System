"""Phase 07 tests for specialist agents, EvaluationAgent, ReportAgent, and LangGraph workflow."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from agents.accessibility_agent import AccessibilityAgent
from agents.base_agent import AgentExecutionError
from agents.consistency_agent import ConsistencyAgent
from agents.evaluation_agent import EvaluationAgent, compute_usability_score
from agents.heuristic_agent import HeuristicEvaluationAgent
from agents.perception_agent import PerceptionAgent
from agents.report_agent import ReportAgent
from agents.usability_agent import UsabilityAgent
from config.settings import ConfigurationError, get_settings
from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    EvaluationFinding,
    ExecutiveSummary,
    PrioritizedRecommendation,
    UsabilityReportOutput,
)
from schemas.perception import DetectedComponent, PerceptionOutput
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


class _StubMultiAgentLLMService:
    """Stub LLMService returning schema-appropriate structured outputs and recording calls."""

    def __init__(
        self,
        *,
        perception_output: PerceptionOutput | None = None,
        specialist_outputs: dict[str, AgentEvaluationOutput] | None = None,
        evaluation_output: AggregatedEvaluationOutput | None = None,
        report_output: UsabilityReportOutput | None = None,
        fail_with: Exception | None = None,
    ) -> None:
        self.perception_output = perception_output
        self.specialist_outputs = specialist_outputs or {}
        self.evaluation_output = evaluation_output
        self.report_output = report_output
        self.fail_with = fail_with
        self.calls: list[dict[str, Any]] = []

    def analyze_image_structured(
        self,
        image_path: str | Path,
        prompt: str,
        schema: type[PerceptionOutput],
        system_prompt: str | None = None,
    ) -> PerceptionOutput:
        self.calls.append({"method": "vision", "schema": schema.__name__, "prompt": prompt})
        if self.fail_with:
            raise self.fail_with
        assert self.perception_output is not None
        return self.perception_output

    def send_structured(
        self,
        prompt: str,
        schema: type[Any],
        system_prompt: str | None = None,
    ) -> Any:
        self.calls.append(
            {
                "method": "text",
                "schema": schema.__name__,
                "system_prompt": system_prompt,
                "prompt": prompt,
            }
        )
        if self.fail_with:
            raise self.fail_with

        if schema is AgentEvaluationOutput:
            header = (system_prompt or "").splitlines()[0] if system_prompt else ""
            for key, output in self.specialist_outputs.items():
                if key in header:
                    return output
            return next(iter(self.specialist_outputs.values()))
        if schema is AggregatedEvaluationOutput:
            assert self.evaluation_output is not None
            return self.evaluation_output
        if schema is UsabilityReportOutput:
            assert self.report_output is not None
            return self.report_output
        raise AssertionError(f"Unexpected schema requested: {schema}")


def _sample_perception() -> PerceptionOutput:
    return PerceptionOutput(
        screen_summary="E-learning login page with email, password, Remember me, and Sign in.",
        apparent_domain="E-learning website",
        theme_appearance="light",
        layout_description="Centered login card on clean light grey backdrop.",
        visual_hierarchy="Welcome back heading and blue Sign in button lead visual focus.",
        dominant_colors=["#FFFFFF", "#F8FAFC", "#2563EB"],
        buttons=[
            DetectedComponent(
                element_id="BTN-001",
                component_type="button",
                label="Sign in",
                region="Bottom of login card",
            )
        ],
        inputs=[
            DetectedComponent(
                element_id="INP-001",
                component_type="input",
                label="Email address",
                region="Middle form",
            ),
            DetectedComponent(
                element_id="INP-002",
                component_type="input",
                label="Password",
                region="Middle form",
            ),
        ],
        navigation=[],
        images=[
            DetectedComponent(
                element_id="IMG-001",
                component_type="logo",
                label="InsideBox",
                region="Top-left",
            )
        ],
        text_elements=[
            DetectedComponent(
                element_id="TXT-001",
                component_type="heading",
                label="Welcome back",
                region="Card header",
            )
        ],
    )


def _sample_finding(issue_id: str, category: str) -> EvaluationFinding:
    return EvaluationFinding(
        issue_id=issue_id,
        title=f"Sample {category} issue",
        description=f"Observed {category} issue from PerceptionOutput.",
        evidence="Based on INP-002 and BTN-001 in PerceptionOutput.",
        severity="Medium",
        recommendation="Add visible inline guidance and clear label contrast.",
        confidence="Medium",
        verification_status="Possible Issue",
        category=category,
        affected_element="INP-002",
    )


@pytest.mark.parametrize(
    ("agent_cls", "expected_name"),
    [
        (UsabilityAgent, "Usability Agent"),
        (AccessibilityAgent, "Accessibility Agent"),
        (ConsistencyAgent, "Consistency Agent"),
        (HeuristicEvaluationAgent, "Heuristic Evaluation Agent"),
    ],
)
def test_specialist_agents_run_independently(
    agent_cls: type[Any], expected_name: str
) -> None:
    """Each specialist agent loads its own prompt and validates structured output."""
    perception = _sample_perception()
    expected_output = AgentEvaluationOutput(
        agent_name=expected_name,
        summary=f"{expected_name} summary",
        findings=[_sample_finding("TST-001", expected_name)],
    )
    stub = _StubMultiAgentLLMService(specialist_outputs={expected_name: expected_output})
    agent = agent_cls(llm_service=stub)

    result = agent.evaluate(perception)
    assert isinstance(result, AgentEvaluationOutput)
    assert result.agent_name == expected_name
    assert len(result.findings) == 1
    assert expected_name in agent.system_prompt


def test_specialist_agent_handles_invalid_input_and_llm_errors() -> None:
    """Specialist agents must raise AgentExecutionError on invalid inputs or LLM failures."""
    stub = _StubMultiAgentLLMService(fail_with=LLMServiceError("API error"))
    agent = UsabilityAgent(llm_service=stub)  # type: ignore[arg-type]

    with pytest.raises(AgentExecutionError, match="requires a valid PerceptionOutput"):
        agent.evaluate("not-a-perception-output")  # type: ignore[arg-type]

    with pytest.raises(AgentExecutionError, match="execution failed"):
        agent.evaluate(_sample_perception())


def test_langgraph_workflow_orchestrates_all_seven_agents() -> None:
    """LangGraph workflow must run Perception -> 4 Specialists -> Evaluation -> Report."""
    perception = _sample_perception()
    specialist_outputs = {
        "Usability Agent": AgentEvaluationOutput(
            agent_name="Usability Agent",
            summary="Clear primary flow with minor guidance gap.",
            findings=[_sample_finding("USB-001", "Usability")],
        ),
        "Accessibility Agent": AgentEvaluationOutput(
            agent_name="Accessibility Agent",
            summary="Placeholder contrast requires programmatic verification.",
            findings=[_sample_finding("ACC-001", "Accessibility")],
        ),
        "Consistency Agent": AgentEvaluationOutput(
            agent_name="Consistency Agent",
            summary="Consistent form controls and primary action styling.",
            findings=[],
        ),
        "Heuristic Evaluation Agent": AgentEvaluationOutput(
            agent_name="Heuristic Evaluation Agent",
            summary="H6/H10 password rule visibility could be improved.",
            findings=[_sample_finding("HEU-001", "Heuristic (H6)")],
        ),
    }
    evaluation_output = AggregatedEvaluationOutput(
        overall_score=82,
        classification="Good",
        general_evaluation="Clean login layout with minor accessibility and guidance improvements.",
        validated_issues=[
            _sample_finding("VAL-001", "Accessibility"),
            _sample_finding("VAL-002", "Heuristic (H6)"),
        ],
        recommendations=[
            PrioritizedRecommendation(
                id="REC-001",
                title="Verify placeholder contrast and add persistent field labels",
                priority="Medium",
                description="Ensure labels remain visible and meet >= 4.5:1 contrast.",
                related_issue_ids=["VAL-001"],
                expected_impact="Improves form readability for low-vision users.",
            )
        ],
        duplicates_merged=["Merged USB-001 into VAL-002"],
        rejected_claims=[],
    )
    report_output = UsabilityReportOutput(
        report_title="Usability Evaluation Report",
        executive_summary=ExecutiveSummary(
            overall_score=82,
            classification="Good",
            general_evaluation="Clean login layout with minor accessibility and guidance improvements.",
            total_issues=2,
            critical_issues=0,
            high_issues=0,
            medium_issues=2,
            low_issues=0,
        ),
        strengths=["Clear centered hierarchy", "Prominent primary Sign in button"],
        final_conclusion="Overall good login usability; address label contrast and password hints.",
        markdown_report="# Usability Evaluation Report\n\nScore: 82/100 (Good)",
    )

    stub = _StubMultiAgentLLMService(
        perception_output=perception,
        specialist_outputs=specialist_outputs,
        evaluation_output=evaluation_output,
        report_output=report_output,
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

    final_state = run_usability_workflow(REAL_SAMPLE_SCREENSHOT, compiled_graph=compiled)
    assert final_state["perception"].apparent_domain == "E-learning website"
    assert final_state["usability"].agent_name == "Usability Agent"
    assert final_state["accessibility"].agent_name == "Accessibility Agent"
    assert final_state["consistency"].agent_name == "Consistency Agent"
    assert final_state["heuristic"].agent_name == "Heuristic Evaluation Agent"
    assert final_state["evaluation"].overall_score == 93
    assert final_state["report"].executive_summary.total_issues == 2
    assert final_state["report"].overall_score == 93
    assert final_state["report"].classification == "Excellent"
    assert final_state["report"].severity_classification.medium == 2
    assert final_state["report"].ui_components["counts"]["buttons"] == 1
    assert len(final_state["report"].usability_findings) == 1
    assert len(final_state["report"].accessibility_findings) == 1
    assert len(final_state["report"].heuristic_evaluation) == 1
    assert len(stub.calls) == 7


def test_explicit_scoring_methodology() -> None:
    """compute_usability_score must deduct severity-weighted penalties deterministically."""
    verified_high = EvaluationFinding(
        issue_id="V-1",
        title="Verified high defect",
        description="High impact defect.",
        evidence="Observed directly.",
        severity="High",
        recommendation="Fix it.",
        confidence="High",
        verification_status="Verified",
    )
    possible_medium = EvaluationFinding(
        issue_id="P-1",
        title="Possible medium defect",
        description="Needs measurement.",
        evidence="Visual cue.",
        severity="Medium",
        recommendation="Verify and fix.",
        confidence="Medium",
        verification_status="Possible Issue",
    )
    rejected = EvaluationFinding(
        issue_id="R-1",
        title="Rejected claim",
        description="Unsupported.",
        evidence="None.",
        severity="Critical",
        recommendation="None.",
        confidence="Low",
        verification_status="Rejected",
    )

    score, classification, counts = compute_usability_score(
        [verified_high, possible_medium, rejected]
    )
    # 100 - 15 (Verified High) - 3.5 (Possible Medium * 0.5) = 81.5 -> 82 (Good)
    assert score == 82
    assert classification == "Good"
    assert counts == {"Critical": 0, "High": 1, "Medium": 1, "Low": 0}


def test_langgraph_workflow_propagates_invalid_screenshot_error(tmp_path: Path) -> None:
    """Workflow must fail cleanly when Perception rejects an invalid image."""
    stub = _StubMultiAgentLLMService()
    compiled = build_usability_workflow(
        perception_agent=PerceptionAgent(llm_service=stub),  # type: ignore[arg-type]
        usability_agent=UsabilityAgent(llm_service=stub),  # type: ignore[arg-type]
        accessibility_agent=AccessibilityAgent(llm_service=stub),  # type: ignore[arg-type]
        consistency_agent=ConsistencyAgent(llm_service=stub),  # type: ignore[arg-type]
        heuristic_agent=HeuristicEvaluationAgent(llm_service=stub),  # type: ignore[arg-type]
        evaluation_agent=EvaluationAgent(llm_service=stub),  # type: ignore[arg-type]
        report_agent=ReportAgent(llm_service=stub),  # type: ignore[arg-type]
    )

    with pytest.raises(UsabilityWorkflowError, match="Perception stage failed"):
        run_usability_workflow(tmp_path / "does_not_exist.png", compiled_graph=compiled)


def test_evaluation_and_report_agents_validate_inputs() -> None:
    """EvaluationAgent and ReportAgent must validate required upstream inputs."""
    stub = _StubMultiAgentLLMService(fail_with=LLMServiceError("API error"))
    eval_agent = EvaluationAgent(llm_service=stub)  # type: ignore[arg-type]
    report_agent = ReportAgent(llm_service=stub)  # type: ignore[arg-type]

    with pytest.raises(AgentExecutionError, match="at least one specialist"):
        eval_agent.aggregate(_sample_perception(), [])

    with pytest.raises(AgentExecutionError, match="AggregatedEvaluationOutput"):
        report_agent.generate(_sample_perception(), [], "invalid")  # type: ignore[arg-type]


def test_live_langgraph_workflow_on_real_screenshot() -> None:
    """Live 7-agent LangGraph integration test when .env has valid API credentials."""
    try:
        get_settings()
    except ConfigurationError as exc:
        pytest.skip(f"Skipping live LangGraph workflow test: {exc}")

    final_state = run_usability_workflow(REAL_SAMPLE_SCREENSHOT)
    assert final_state["report"].executive_summary.overall_score >= 0
