"""Phase 12 & 13 tests for JSON and standalone HTML report generation."""

from __future__ import annotations

import json
from pathlib import Path

from reports.evaluation_report import (
    build_json_evaluation_report,
    render_html_evaluation_report,
    save_html_evaluation_report,
    save_json_evaluation_report,
)
from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    EvaluationFinding,
    ExecutiveSummary,
    PrioritizedRecommendation,
    UsabilityReportOutput,
)
from schemas.perception import DetectedComponent, PerceptionOutput
from schemas.report import JsonEvaluationReport
from validation.validator import EvaluationValidator


def _build_sample_workflow_state() -> dict:
    perception = PerceptionOutput(
        screen_summary="E-commerce checkout screen",
        apparent_domain="E-commerce",
        theme_appearance="light",
        layout_description="Single-column product summary",
        visual_hierarchy="Heading above CTA",
        buttons=[
            DetectedComponent(
                element_id="BTN-001",
                component_type="button",
                label="Proceed <script>alert('xss')</script>",
                region="Bottom",
            )
        ],
    )
    finding = EvaluationFinding(
        issue_id="HEU-001",
        title="Cryptic label <img src=x onerror=alert(1)>",
        description="Unclear action label.",
        evidence="Button text is ambiguous.",
        severity="High",
        recommendation="Use explicit label such as 'Proceed to Checkout'.",
        confidence="High",
        verification_status="Verified",
        category="Heuristic (H2)",
        affected_element="BTN-001",
    )
    usability = AgentEvaluationOutput(
        agent_name="Usability Agent",
        summary="Checkout flow evaluated.",
        findings=[],
    )
    accessibility = AgentEvaluationOutput(
        agent_name="Accessibility Agent",
        summary="No blocking barriers detected.",
        findings=[],
    )
    consistency = AgentEvaluationOutput(
        agent_name="Consistency Agent",
        summary="Consistent typography.",
        findings=[],
    )
    heuristic = AgentEvaluationOutput(
        agent_name="Heuristic Evaluation Agent",
        summary="H2 label clarity violation.",
        findings=[finding],
    )
    evaluation = AggregatedEvaluationOutput(
        overall_score=85,
        classification="Good",
        general_evaluation="Good layout with one high-priority label defect.",
        validated_issues=[finding],
        recommendations=[
            PrioritizedRecommendation(
                id="REC-001",
                title="Clarify checkout CTA text",
                priority="High",
                description="Rename button to 'Proceed to Checkout'.",
                related_issue_ids=["HEU-001"],
            )
        ],
    )
    report = UsabilityReportOutput(
        executive_summary=ExecutiveSummary(
            overall_score=85,
            classification="Good",
            general_evaluation="Good layout with one high-priority label defect.",
            total_issues=1,
            critical_issues=0,
            high_issues=1,
            medium_issues=0,
            low_issues=0,
        ),
        overall_score=85,
        classification="Good",
        final_conclusion="Fix CTA wording before release.",
        markdown_report="# Report",
    )
    return {
        "perception": perception,
        "usability": usability,
        "accessibility": accessibility,
        "consistency": consistency,
        "heuristic": heuristic,
        "evaluation": evaluation,
        "report": report,
        "agent_statuses": {
            "perception": "Completed",
            "usability": "Completed",
            "accessibility": "Completed",
            "consistency": "Completed",
            "heuristic": "Completed",
            "evaluation": "Completed",
            "report": "Completed",
        },
    }


def test_json_and_standalone_html_report_generation(tmp_path: Path) -> None:
    """JSON and standalone HTML reports must validate via Pydantic, escape HTML, and save cleanly."""
    state = _build_sample_workflow_state()
    validated = EvaluationValidator().validate(state, evaluation_id="eval-rep-01")

    json_report = build_json_evaluation_report(
        evaluation_id="eval-rep-01",
        validated=validated,
        workflow_state=state,
        screenshot_info={"filename": "ecommerce.png", "width": 800, "height": 480},
        target_url="https://shop.example.com",
        mode="complete_evaluation",
    )
    assert isinstance(json_report, JsonEvaluationReport)
    assert json_report.overall_score == 85
    assert json_report.severity_levels["high"] == 1
    assert json_report.validation_status == "valid"

    json_path = save_json_evaluation_report(json_report, output_dir=tmp_path)
    assert json_path.exists()
    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    assert loaded["evaluation_id"] == "eval-rep-01"
    assert loaded["overall_score"] == 85

    html_content = render_html_evaluation_report(json_report)
    assert "<!doctype html>" in html_content.lower()
    assert "Usability Evaluation Report" in html_content
    assert "Executive Summary" in html_content
    assert "Heuristic Evaluation" in html_content
    assert "@media print" in html_content
    # Safe HTML escaping verified against XSS payloads
    assert "<script>alert('xss')</script>" not in html_content
    assert "&lt;img src=x onerror=alert(1)&gt;" in html_content

    html_path = save_html_evaluation_report(json_report, output_dir=tmp_path)
    assert html_path.exists()
    assert html_path.read_text(encoding="utf-8").startswith("<!doctype html>")
