"""Phase 10 unit tests for multi-agent validation, deduplication, consistency, and retries."""

from __future__ import annotations

from typing import Any

import pytest

from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    EvaluationFinding,
    ExecutiveSummary,
    UsabilityReportOutput,
)
from schemas.perception import DetectedComponent, PerceptionOutput
from schemas.validation import ValidatedEvaluationResult
from validation.retry import RetryExhaustedError, execute_with_retry
from validation.validator import (
    EvaluationValidator,
    normalize_severity,
    validate_score,
)


def _valid_finding(
    issue_id: str = "VAL-001",
    title: str = "Low contrast placeholder",
    severity: str = "Medium",
    affected_element: str = "INP-001",
    verification_status: str = "Verified",
) -> dict[str, Any]:
    return {
        "issue_id": issue_id,
        "title": title,
        "description": "Placeholder text is difficult to read.",
        "evidence": "Observed in INP-001.",
        "severity": severity,
        "recommendation": "Use a persistent label with >= 4.5:1 contrast.",
        "confidence": "High",
        "verification_status": verification_status,
        "category": "Accessibility",
        "affected_element": affected_element,
    }


def _valid_7_agent_state() -> dict[str, Any]:
    perception = PerceptionOutput(
        screen_summary="Login page",
        apparent_domain="E-learning",
        theme_appearance="light",
        layout_description="Centered card",
        visual_hierarchy="Heading then primary CTA",
        buttons=[
            DetectedComponent(
                element_id="BTN-001",
                component_type="button",
                label="Sign in",
                region="Center",
            )
        ],
    )
    finding_u = EvaluationFinding(**_valid_finding("USB-001", "Missing password hint", "Low", "INP-002"))
    finding_a = EvaluationFinding(**_valid_finding("ACC-001", "Low contrast placeholder", "High", "INP-001"))

    usability = AgentEvaluationOutput(
        agent_name="Usability Agent",
        summary="Clear login flow with minor guidance issue.",
        findings=[finding_u],
    )
    accessibility = AgentEvaluationOutput(
        agent_name="Accessibility Agent",
        summary="Placeholder contrast issue detected.",
        findings=[finding_a],
    )
    consistency = AgentEvaluationOutput(
        agent_name="Consistency Agent",
        summary="Consistent styling across form controls.",
        findings=[],
    )
    heuristic = AgentEvaluationOutput(
        agent_name="Heuristic Evaluation Agent",
        summary="No major heuristic defects beyond minor guidance.",
        findings=[],
    )
    evaluation = AggregatedEvaluationOutput(
        overall_score=83,
        classification="Good",
        general_evaluation="Good login interface with two improvements.",
        validated_issues=[finding_a, finding_u],
        recommendations=[],
    )
    report = UsabilityReportOutput(
        executive_summary=ExecutiveSummary(
            overall_score=83,
            classification="Good",
            general_evaluation="Good login interface with two improvements.",
            total_issues=2,
            critical_issues=0,
            high_issues=1,
            medium_issues=0,
            low_issues=1,
        ),
        overall_score=83,
        classification="Good",
        final_conclusion="Ready with minor accessibility and guidance fixes.",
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


def test_validator_passes_valid_seven_agent_results() -> None:
    """Valid 7-agent state should validate cleanly with normalized lowercase severities."""
    state = _valid_7_agent_state()
    validator = EvaluationValidator()

    result = validator.validate(state, evaluation_id="eval-test-001")
    assert isinstance(result, ValidatedEvaluationResult)
    assert result.evaluation_id == "eval-test-001"
    assert result.validation_status == "valid"
    assert result.overall_score == 83
    assert result.validation_errors == []
    assert result.missing_agents == []
    assert result.failed_agents == []
    assert len(result.agent_results) == 7
    assert {issue.severity for issue in result.issues} == {"high", "low"}


def test_score_and_severity_validators_reject_invalid_values() -> None:
    """Scores outside 0-100 and unknown severities must raise clear ValueErrors."""
    assert validate_score(0) == 0
    assert validate_score(100) == 100
    assert normalize_severity("Critical") == "critical"

    for bad_score in (-1, 101, float("nan"), True, "85"):
        with pytest.raises(ValueError):
            validate_score(bad_score)

    for bad_sev in ("blocker", "urgent", "", 123):
        with pytest.raises(ValueError):
            normalize_severity(bad_sev)


def test_validator_detects_missing_and_failed_agents_without_faking_success() -> None:
    """Missing or failed agent results must remain missing/failed and never turn completed."""
    state = _valid_7_agent_state()
    state.pop("heuristic")
    state["agent_statuses"].pop("heuristic")

    state["consistency"] = AgentEvaluationOutput(
        agent_name="Consistency Agent",
        summary="Consistency Agent failed: LLM timeout",
        findings=[],
    )
    state["agent_statuses"]["consistency"] = "Failed"

    result = EvaluationValidator().validate(state)
    assert result.validation_status == "partial"
    assert result.agent_results["heuristic"].status == "missing"
    assert result.agent_results["consistency"].status == "failed"
    assert "heuristic" in result.missing_agents
    assert "consistency" in result.failed_agents
    assert any(e.code == "missing_result" and e.agent_name == "heuristic" for e in result.validation_errors)
    assert any(e.code == "failed_agent" and e.agent_name == "consistency" for e in result.validation_errors)


def test_validator_detects_malformed_json_invalid_score_and_invalid_severity() -> None:
    """Malformed JSON strings, out-of-range scores, and bad severities must be flagged."""
    state = _valid_7_agent_state()
    state["perception"] = "{not valid json"
    state["usability"] = {
        "agent_name": "Usability Agent",
        "summary": "Parsed dict",
        "findings": [_valid_finding(severity="Blocker")],
    }
    state["evaluation"] = {
        "overall_score": 140,
        "classification": "Excellent",
        "general_evaluation": "Bad score",
        "validated_issues": [],
    }

    result = EvaluationValidator().validate(state)
    assert result.validation_status == "invalid"
    assert result.agent_results["perception"].status == "malformed"
    assert result.agent_results["usability"].status == "malformed"
    assert result.agent_results["evaluation"].status == "malformed"
    codes = {e.code for e in result.validation_errors}
    assert "malformed_response" in codes
    assert "invalid_severity" in codes
    assert "invalid_score" in codes


def test_validator_detects_duplicate_issues_and_merges_them() -> None:
    """Duplicate issues across agents should be merged and recorded as duplicate_issue warnings."""
    state = _valid_7_agent_state()
    dup_finding = EvaluationFinding(
        **_valid_finding(
            issue_id="CON-009",
            title="Low   contrast placeholder",
            severity="Critical",
            affected_element="INP-001",
        )
    )
    state["consistency"] = AgentEvaluationOutput(
        agent_name="Consistency Agent",
        summary="Duplicate issue reported.",
        findings=[dup_finding],
    )

    result = EvaluationValidator().validate(state)
    assert result.duplicates_removed >= 1
    assert any(e.code == "duplicate_issue" for e in result.validation_errors)
    merged = next(i for i in result.issues if i.title.lower().startswith("low"))
    assert "accessibility" in merged.source_agents
    assert "consistency" in merged.source_agents

    # Also verify direct specialist-level merge keeps highest severity when evaluation is absent.
    state_no_eval = dict(state)
    state_no_eval.pop("evaluation")
    spec_only = EvaluationValidator().validate(state_no_eval)
    spec_merged = next(i for i in spec_only.issues if i.title.lower().startswith("low"))
    assert spec_merged.severity == "critical"


def test_validator_detects_inconsistent_scores_counts_and_classifications() -> None:
    """Cross-agent score, classification, and issue-count mismatches must be detected."""
    state = _valid_7_agent_state()
    # Evaluation score=100 despite verified High issue + mismatch with Report score=83
    state["evaluation"] = {
        "overall_score": 100,
        "classification": "Poor",
        "general_evaluation": "Contradictory summary",
        "validated_issues": [_valid_finding(severity="High", verification_status="Verified")],
    }

    result = EvaluationValidator().validate(state)
    assert result.validation_status == "partial"
    inconsistency_msgs = " ".join(result.inconsistencies_detected)
    assert "classification mismatch" in inconsistency_msgs.lower()
    assert "score mismatch" in inconsistency_msgs.lower()
    assert "total issues" in inconsistency_msgs.lower()
    assert "100 despite verified" in inconsistency_msgs.lower()
    assert any(e.code == "inconsistent_result" for e in result.validation_errors)


def test_execute_with_retry_succeeds_after_transient_error_and_raises_on_exhaustion() -> None:
    """execute_with_retry should retry transient failures and raise RetryExhaustedError when exhausted."""
    attempts = {"count": 0}

    def flaky_operation() -> dict[str, int]:
        attempts["count"] += 1
        if attempts["count"] < 2:
            raise ValueError("Transient malformed output")
        return {"score": 90}

    res = execute_with_retry(
        flaky_operation,
        max_retries=2,
        validator=lambda r: 0 <= r["score"] <= 100,
        operation_name="flaky_check",
    )
    assert res == {"score": 90}
    assert attempts["count"] == 2

    def always_bad() -> dict[str, int]:
        return {"score": 999}

    with pytest.raises(RetryExhaustedError, match="failed validation check"):
        execute_with_retry(
            always_bad,
            max_retries=1,
            validator=lambda r: 0 <= r["score"] <= 100,
            operation_name="always_bad_check",
        )
