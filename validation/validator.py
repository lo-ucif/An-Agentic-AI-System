"""Phase 10: Complete validation layer for the 7-agent usability evaluation system."""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Mapping
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ValidationError

from agents.evaluation_agent import classify_score
from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    UsabilityReportOutput,
)
from schemas.perception import PerceptionOutput
from schemas.validation import (
    AgentExecutionStatus,
    NormalizedConfidence,
    NormalizedSeverity,
    OverallValidationStatus,
    ValidatedAgentResult,
    ValidatedEvaluationResult,
    ValidatedIssue,
    ValidationErrorDetail,
)

logger = logging.getLogger(__name__)

EXPECTED_AGENTS: tuple[str, ...] = (
    "perception",
    "usability",
    "accessibility",
    "consistency",
    "heuristic",
    "evaluation",
    "report",
)

_SPECIALIST_AGENTS: tuple[str, ...] = (
    "usability",
    "accessibility",
    "consistency",
    "heuristic",
)

_SEVERITY_RANK: dict[NormalizedSeverity, int] = {
    "critical": 4,
    "high": 3,
    "medium": 2,
    "low": 1,
}

_VALID_SEVERITIES = {"low", "medium", "high", "critical"}
_VALID_CONFIDENCES = {"low", "medium", "high"}


def normalize_severity(raw_value: Any) -> NormalizedSeverity:
    """Validate and normalize severity to lowercase: low, medium, high, or critical."""
    if not isinstance(raw_value, str):
        raise ValueError(f"Severity must be a string, got {type(raw_value).__name__}.")
    cleaned = raw_value.strip().lower()
    if cleaned not in _VALID_SEVERITIES:
        raise ValueError(
            f"Invalid severity '{raw_value}'. Expected one of: low, medium, high, critical."
        )
    return cleaned  # type: ignore[return-value]


def normalize_confidence(raw_value: Any) -> NormalizedConfidence:
    """Validate and normalize confidence level to low, medium, or high."""
    if not isinstance(raw_value, str):
        raise ValueError(f"Confidence must be a string, got {type(raw_value).__name__}.")
    cleaned = raw_value.strip().lower()
    if cleaned not in _VALID_CONFIDENCES:
        raise ValueError(
            f"Invalid confidence '{raw_value}'. Expected one of: low, medium, high."
        )
    return cleaned  # type: ignore[return-value]


def validate_score(raw_score: Any) -> int:
    """Validate that an evaluation score is a finite number in [0, 100]."""
    if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
        raise ValueError(
            f"Score must be an integer or float between 0 and 100, got {type(raw_score).__name__}."
        )
    if math.isnan(raw_score) or math.isinf(raw_score):
        raise ValueError("Score must be a finite number.")
    if raw_score < 0 or raw_score > 100:
        raise ValueError(f"Score {raw_score} is out of valid range [0, 100].")
    return int(round(raw_score))


def _coerce_payload(raw: Any) -> dict[str, Any]:
    """Convert a BaseModel, JSON string, or Mapping into a Python dict."""
    if isinstance(raw, BaseModel):
        return raw.model_dump()
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON string: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ValueError(
                f"Expected JSON object, got {type(parsed).__name__}."
            )
        return parsed
    if isinstance(raw, Mapping):
        return dict(raw)
    raise ValueError(
        f"Malformed agent payload type: expected dict, JSON string, or Pydantic model, got {type(raw).__name__}."
    )


def _normalize_issue_dict(
    raw_issue: Any,
    *,
    source_agent: str,
    errors: list[ValidationErrorDetail],
) -> ValidatedIssue | None:
    """Validate and normalize a single issue dictionary into ValidatedIssue."""
    if isinstance(raw_issue, BaseModel):
        issue_dict = raw_issue.model_dump()
    elif isinstance(raw_issue, Mapping):
        issue_dict = dict(raw_issue)
    else:
        errors.append(
            ValidationErrorDetail(
                code="malformed_response",
                agent_name=source_agent,
                field="findings",
                message=f"Issue item must be an object, got {type(raw_issue).__name__}.",
            )
        )
        return None

    required_text_fields = ("issue_id", "title", "description", "evidence", "recommendation")
    for req_field in required_text_fields:
        val = issue_dict.get(req_field)
        if not isinstance(val, str) or not val.strip():
            errors.append(
                ValidationErrorDetail(
                    code="invalid_field",
                    agent_name=source_agent,
                    field=req_field,
                    message=f"Issue missing or empty required field '{req_field}'.",
                )
            )
            return None

    try:
        severity = normalize_severity(issue_dict.get("severity"))
    except ValueError as exc:
        errors.append(
            ValidationErrorDetail(
                code="invalid_severity",
                agent_name=source_agent,
                field="severity",
                message=str(exc),
            )
        )
        return None

    try:
        confidence = normalize_confidence(issue_dict.get("confidence", "medium"))
    except ValueError as exc:
        errors.append(
            ValidationErrorDetail(
                code="invalid_field",
                agent_name=source_agent,
                field="confidence",
                message=str(exc),
            )
        )
        return None

    verification_status = str(issue_dict.get("verification_status") or "Possible Issue").strip()
    return ValidatedIssue(
        issue_id=issue_dict["issue_id"].strip(),
        title=issue_dict["title"].strip(),
        description=issue_dict["description"].strip(),
        evidence=issue_dict["evidence"].strip(),
        severity=severity,
        recommendation=issue_dict["recommendation"].strip(),
        confidence=confidence,
        verification_status=verification_status,
        category=str(issue_dict["category"]).strip() if issue_dict.get("category") else None,
        affected_element=str(issue_dict["affected_element"]).strip()
        if issue_dict.get("affected_element")
        else None,
        source_agents=[source_agent],
    )


def _deduplicate_issues(
    issues: list[ValidatedIssue],
    errors: list[ValidationErrorDetail],
) -> tuple[list[ValidatedIssue], int]:
    """Merge duplicate issues by normalized (title, affected_element) or identical description."""
    unique: list[ValidatedIssue] = []
    by_key: dict[tuple[str, str], ValidatedIssue] = {}
    duplicates_removed = 0

    for issue in issues:
        norm_title = " ".join(issue.title.lower().split())
        norm_target = " ".join((issue.affected_element or "").lower().split())
        dedup_key = (norm_title, norm_target)

        if dedup_key in by_key:
            existing = by_key[dedup_key]
            duplicates_removed += 1
            for src in issue.source_agents:
                if src not in existing.source_agents:
                    existing.source_agents.append(src)
            if _SEVERITY_RANK[issue.severity] > _SEVERITY_RANK[existing.severity]:
                existing.severity = issue.severity
            if existing.verification_status != "Verified" and issue.verification_status == "Verified":
                existing.verification_status = "Verified"

            errors.append(
                ValidationErrorDetail(
                    code="duplicate_issue",
                    agent_name=", ".join(issue.source_agents),
                    field="issues",
                    message=(
                        f"Duplicate issue '{issue.title}' ({issue.issue_id}) "
                        f"merged with '{existing.issue_id}'."
                    ),
                    severity="warning",
                )
            )
        else:
            copied = issue.model_copy(deep=True)
            by_key[dedup_key] = copied
            unique.append(copied)

    return unique, duplicates_removed


class EvaluationValidator:
    """Validates outputs from all seven agents and checks consistency & duplicates."""

    def validate(
        self,
        raw_state_or_results: Mapping[str, Any],
        *,
        evaluation_id: str | None = None,
    ) -> ValidatedEvaluationResult:
        """Validate agent outputs, scores, severities, statuses, duplicates, and consistency."""
        eval_id = evaluation_id or f"eval-{uuid4().hex[:12]}"
        if not isinstance(raw_state_or_results, Mapping):
            raise TypeError(
                f"Expected Mapping of agent outputs, got {type(raw_state_or_results).__name__}."
            )

        validation_errors: list[ValidationErrorDetail] = []
        agent_results: dict[str, ValidatedAgentResult] = {}
        reported_statuses = dict(raw_state_or_results.get("agent_statuses") or {})

        raw_perception = raw_state_or_results.get("perception")
        raw_evaluation = raw_state_or_results.get("evaluation")
        raw_report = raw_state_or_results.get("report")

        # 1. Validate Perception Agent
        agent_results["perception"] = self._validate_perception(
            raw_perception,
            reported_status=reported_statuses.get("perception"),
            errors=validation_errors,
        )

        # 2. Validate 4 Specialist Agents
        specialist_issues: list[ValidatedIssue] = []
        for agent_key in _SPECIALIST_AGENTS:
            res = self._validate_specialist(
                agent_key,
                raw_state_or_results.get(agent_key),
                reported_status=reported_statuses.get(agent_key),
                errors=validation_errors,
            )
            agent_results[agent_key] = res
            specialist_issues.extend(res.issues)

        # 3. Validate Evaluation Agent
        eval_result, eval_score, eval_classification, eval_issues = self._validate_evaluation(
            raw_evaluation,
            reported_status=reported_statuses.get("evaluation"),
            errors=validation_errors,
        )
        agent_results["evaluation"] = eval_result

        # 4. Validate Report Agent
        report_result, report_score, report_classification, report_total = self._validate_report(
            raw_report,
            reported_status=reported_statuses.get("report"),
            errors=validation_errors,
        )
        agent_results["report"] = report_result

        # 5. Deduplicate specialist issues to detect cross-agent overlap, and deduplicate
        #    evaluation issues internally without flagging expected evaluation-vs-specialist overlap.
        specialist_errors: list[ValidationErrorDetail] = []
        deduped_specialists, spec_dups = _deduplicate_issues(
            specialist_issues, specialist_errors
        )
        validation_errors.extend(specialist_errors)

        if eval_issues:
            eval_dup_errors: list[ValidationErrorDetail] = []
            deduped_issues, eval_dups = _deduplicate_issues(eval_issues, eval_dup_errors)
            validation_errors.extend(eval_dup_errors)
            duplicates_removed = spec_dups + eval_dups

            # Propagate source_agents from specialist detections onto validated evaluation issues.
            spec_by_key = {
                (" ".join(i.title.lower().split()), " ".join((i.affected_element or "").lower().split())): i
                for i in deduped_specialists
            }
            for issue in deduped_issues:
                key = (" ".join(issue.title.lower().split()), " ".join((issue.affected_element or "").lower().split()))
                if key in spec_by_key:
                    for src in spec_by_key[key].source_agents:
                        if src not in issue.source_agents:
                            issue.source_agents.append(src)
        else:
            deduped_issues = deduped_specialists
            duplicates_removed = spec_dups

        # 6. Check cross-agent consistency
        inconsistencies: list[str] = []
        self._check_consistency(
            agent_results=agent_results,
            eval_score=eval_score,
            eval_classification=eval_classification,
            eval_issues=eval_issues,
            report_score=report_score,
            report_classification=report_classification,
            report_total=report_total,
            inconsistencies=inconsistencies,
            errors=validation_errors,
        )

        missing_agents = [
            name for name, res in agent_results.items() if res.status == "missing"
        ]
        failed_agents = [
            name
            for name, res in agent_results.items()
            if res.status in {"failed", "malformed"}
        ]

        overall_score = eval_score if eval_score is not None else report_score
        validation_status = self._determine_validation_status(
            agent_results=agent_results,
            overall_score=overall_score,
            errors=validation_errors,
        )

        logger.info(
            "Validation %s finished: status=%s, score=%s, issues=%d, errors=%d",
            eval_id,
            validation_status,
            overall_score,
            len(deduped_issues),
            len(validation_errors),
        )

        return ValidatedEvaluationResult(
            evaluation_id=eval_id,
            validation_status=validation_status,
            agent_results=agent_results,
            overall_score=overall_score,
            issues=deduped_issues,
            validation_errors=validation_errors,
            duplicates_removed=duplicates_removed,
            inconsistencies_detected=inconsistencies,
            missing_agents=missing_agents,
            failed_agents=failed_agents,
        )

    def _validate_perception(
        self,
        raw: Any,
        *,
        reported_status: str | None,
        errors: list[ValidationErrorDetail],
    ) -> ValidatedAgentResult:
        if reported_status == "Failed":
            msg = "Perception Agent execution reported status 'Failed'."
            errors.append(
                ValidationErrorDetail(code="failed_agent", agent_name="perception", message=msg)
            )
            return ValidatedAgentResult(
                agent_name="perception",
                status="failed",
                errors=[msg],
                raw_present=raw is not None,
            )

        if raw is None:
            msg = "Perception Agent result is missing."
            errors.append(
                ValidationErrorDetail(code="missing_result", agent_name="perception", message=msg)
            )
            return ValidatedAgentResult(
                agent_name="perception",
                status="missing",
                errors=[msg],
                raw_present=False,
            )

        try:
            payload = _coerce_payload(raw)
            parsed = PerceptionOutput.model_validate(payload)
        except (ValueError, ValidationError) as exc:
            msg = f"Malformed Perception Agent output: {exc}"
            errors.append(
                ValidationErrorDetail(
                    code="malformed_response", agent_name="perception", message=msg
                )
            )
            return ValidatedAgentResult(
                agent_name="perception",
                status="malformed",
                errors=[msg],
                raw_present=True,
            )

        total_components = (
            len(parsed.buttons)
            + len(parsed.inputs)
            + len(parsed.navigation)
            + len(parsed.images)
            + len(parsed.text_elements)
        )
        return ValidatedAgentResult(
            agent_name="perception",
            status="completed",
            summary=parsed.screen_summary,
            findings_count=total_components,
        )

    def _validate_specialist(
        self,
        agent_key: str,
        raw: Any,
        *,
        reported_status: str | None,
        errors: list[ValidationErrorDetail],
    ) -> ValidatedAgentResult:
        if raw is None:
            if reported_status == "Failed":
                msg = f"{agent_key.title()} Agent reported status 'Failed' with no output."
                errors.append(
                    ValidationErrorDetail(code="failed_agent", agent_name=agent_key, message=msg)
                )
                return ValidatedAgentResult(
                    agent_name=agent_key, status="failed", errors=[msg], raw_present=False
                )
            msg = f"{agent_key.title()} Agent result is missing."
            errors.append(
                ValidationErrorDetail(code="missing_result", agent_name=agent_key, message=msg)
            )
            return ValidatedAgentResult(
                agent_name=agent_key, status="missing", errors=[msg], raw_present=False
            )

        try:
            payload = _coerce_payload(raw)
        except ValueError as exc:
            msg = f"Malformed {agent_key} payload: {exc}"
            errors.append(
                ValidationErrorDetail(
                    code="malformed_response", agent_name=agent_key, message=msg
                )
            )
            return ValidatedAgentResult(
                agent_name=agent_key, status="malformed", errors=[msg]
            )

        summary_text = str(payload.get("summary") or "")
        if reported_status == "Failed" or summary_text.lower().startswith(
            ("agent failed:", "failed:")
        ) or "failed:" in summary_text.lower() and not payload.get("findings"):
            # Explicit failed-agent preservation: never convert a failed agent to completed.
            if reported_status == "Failed" or summary_text.lower().startswith(
                (
                    "usability agent failed:",
                    "accessibility agent failed:",
                    "consistency agent failed:",
                    "heuristic evaluation agent failed:",
                    "agent failed:",
                )
            ):
                msg = summary_text or f"{agent_key.title()} Agent failed."
                errors.append(
                    ValidationErrorDetail(code="failed_agent", agent_name=agent_key, message=msg)
                )
                return ValidatedAgentResult(
                    agent_name=agent_key,
                    status="failed",
                    summary=summary_text or None,
                    errors=[msg],
                )

        for req in ("agent_name", "summary"):
            val = payload.get(req)
            if not isinstance(val, str) or not val.strip():
                msg = f"{agent_key} missing required field '{req}'."
                errors.append(
                    ValidationErrorDetail(
                        code="invalid_field", agent_name=agent_key, field=req, message=msg
                    )
                )
                return ValidatedAgentResult(
                    agent_name=agent_key, status="malformed", errors=[msg]
                )

        raw_findings = payload.get("findings", [])
        if not isinstance(raw_findings, list):
            msg = f"{agent_key} field 'findings' must be a list."
            errors.append(
                ValidationErrorDetail(
                    code="malformed_response",
                    agent_name=agent_key,
                    field="findings",
                    message=msg,
                )
            )
            return ValidatedAgentResult(
                agent_name=agent_key, status="malformed", errors=[msg]
            )

        # Validate issue fields/severities explicitly before schema check for precise errors.
        agent_errors_before = len(errors)
        normalized_issues: list[ValidatedIssue] = []
        for item in raw_findings:
            issue = _normalize_issue_dict(item, source_agent=agent_key, errors=errors)
            if issue is not None:
                normalized_issues.append(issue)

        if len(errors) > agent_errors_before:
            return ValidatedAgentResult(
                agent_name=agent_key,
                status="malformed",
                summary=summary_text,
                findings_count=len(normalized_issues),
                issues=normalized_issues,
                errors=[e.message for e in errors[agent_errors_before:]],
            )

        try:
            AgentEvaluationOutput.model_validate(payload)
        except ValidationError as exc:
            msg = f"Malformed {agent_key} schema output: {exc}"
            errors.append(
                ValidationErrorDetail(
                    code="malformed_response", agent_name=agent_key, message=msg
                )
            )
            return ValidatedAgentResult(
                agent_name=agent_key, status="malformed", errors=[msg]
            )

        return ValidatedAgentResult(
            agent_name=agent_key,
            status="completed",
            summary=summary_text,
            findings_count=len(normalized_issues),
            issues=normalized_issues,
        )

    def _validate_evaluation(
        self,
        raw: Any,
        *,
        reported_status: str | None,
        errors: list[ValidationErrorDetail],
    ) -> tuple[ValidatedAgentResult, int | None, str | None, list[ValidatedIssue]]:
        if reported_status == "Failed":
            msg = "Evaluation Agent reported status 'Failed'."
            errors.append(
                ValidationErrorDetail(code="failed_agent", agent_name="evaluation", message=msg)
            )
            return (
                ValidatedAgentResult(
                    agent_name="evaluation",
                    status="failed",
                    errors=[msg],
                    raw_present=raw is not None,
                ),
                None,
                None,
                [],
            )

        if raw is None:
            msg = "Evaluation Agent result is missing."
            errors.append(
                ValidationErrorDetail(code="missing_result", agent_name="evaluation", message=msg)
            )
            return (
                ValidatedAgentResult(
                    agent_name="evaluation", status="missing", errors=[msg], raw_present=False
                ),
                None,
                None,
                [],
            )

        try:
            payload = _coerce_payload(raw)
        except ValueError as exc:
            msg = f"Malformed Evaluation Agent payload: {exc}"
            errors.append(
                ValidationErrorDetail(
                    code="malformed_response", agent_name="evaluation", message=msg
                )
            )
            return (
                ValidatedAgentResult(agent_name="evaluation", status="malformed", errors=[msg]),
                None,
                None,
                [],
            )

        try:
            score = validate_score(payload.get("overall_score"))
        except ValueError as exc:
            msg = f"Evaluation Agent score error: {exc}"
            errors.append(
                ValidationErrorDetail(
                    code="invalid_score",
                    agent_name="evaluation",
                    field="overall_score",
                    message=msg,
                )
            )
            return (
                ValidatedAgentResult(agent_name="evaluation", status="malformed", errors=[msg]),
                None,
                None,
                [],
            )

        general_eval = payload.get("general_evaluation")
        if not isinstance(general_eval, str) or not general_eval.strip():
            msg = "Evaluation Agent missing required field 'general_evaluation'."
            errors.append(
                ValidationErrorDetail(
                    code="invalid_field",
                    agent_name="evaluation",
                    field="general_evaluation",
                    message=msg,
                )
            )
            return (
                ValidatedAgentResult(agent_name="evaluation", status="malformed", errors=[msg]),
                None,
                None,
                [],
            )

        raw_issues = payload.get("validated_issues", [])
        if not isinstance(raw_issues, list):
            msg = "Evaluation Agent field 'validated_issues' must be a list."
            errors.append(
                ValidationErrorDetail(
                    code="malformed_response",
                    agent_name="evaluation",
                    field="validated_issues",
                    message=msg,
                )
            )
            return (
                ValidatedAgentResult(agent_name="evaluation", status="malformed", errors=[msg]),
                None,
                None,
                [],
            )

        errors_before = len(errors)
        normalized_issues: list[ValidatedIssue] = []
        for item in raw_issues:
            issue = _normalize_issue_dict(item, source_agent="evaluation", errors=errors)
            if issue is not None:
                normalized_issues.append(issue)

        if len(errors) > errors_before:
            return (
                ValidatedAgentResult(
                    agent_name="evaluation",
                    status="malformed",
                    score=score,
                    errors=[e.message for e in errors[errors_before:]],
                ),
                None,
                None,
                [],
            )

        try:
            parsed = AggregatedEvaluationOutput.model_validate(payload)
        except ValidationError as exc:
            msg = f"Malformed Evaluation Agent schema output: {exc}"
            errors.append(
                ValidationErrorDetail(
                    code="malformed_response", agent_name="evaluation", message=msg
                )
            )
            return (
                ValidatedAgentResult(agent_name="evaluation", status="malformed", errors=[msg]),
                None,
                None,
                [],
            )

        return (
            ValidatedAgentResult(
                agent_name="evaluation",
                status="completed",
                score=score,
                summary=parsed.general_evaluation,
                findings_count=len(normalized_issues),
                issues=normalized_issues,
            ),
            score,
            parsed.classification,
            normalized_issues,
        )

    def _validate_report(
        self,
        raw: Any,
        *,
        reported_status: str | None,
        errors: list[ValidationErrorDetail],
    ) -> tuple[ValidatedAgentResult, int | None, str | None, int | None]:
        if reported_status == "Failed":
            msg = "Report Agent reported status 'Failed'."
            errors.append(
                ValidationErrorDetail(code="failed_agent", agent_name="report", message=msg)
            )
            return (
                ValidatedAgentResult(
                    agent_name="report",
                    status="failed",
                    errors=[msg],
                    raw_present=raw is not None,
                ),
                None,
                None,
                None,
            )

        if raw is None:
            msg = "Report Agent result is missing."
            errors.append(
                ValidationErrorDetail(code="missing_result", agent_name="report", message=msg)
            )
            return (
                ValidatedAgentResult(
                    agent_name="report", status="missing", errors=[msg], raw_present=False
                ),
                None,
                None,
                None,
            )

        try:
            payload = _coerce_payload(raw)
        except ValueError as exc:
            msg = f"Malformed Report Agent payload: {exc}"
            errors.append(
                ValidationErrorDetail(
                    code="malformed_response", agent_name="report", message=msg
                )
            )
            return (
                ValidatedAgentResult(agent_name="report", status="malformed", errors=[msg]),
                None,
                None,
                None,
            )

        exec_summary = payload.get("executive_summary")
        if not isinstance(exec_summary, Mapping):
            msg = "Report Agent missing required object 'executive_summary'."
            errors.append(
                ValidationErrorDetail(
                    code="invalid_field",
                    agent_name="report",
                    field="executive_summary",
                    message=msg,
                )
            )
            return (
                ValidatedAgentResult(agent_name="report", status="malformed", errors=[msg]),
                None,
                None,
                None,
            )

        try:
            exec_score = validate_score(exec_summary.get("overall_score"))
        except ValueError as exc:
            msg = f"Report Agent executive_summary score error: {exc}"
            errors.append(
                ValidationErrorDetail(
                    code="invalid_score",
                    agent_name="report",
                    field="executive_summary.overall_score",
                    message=msg,
                )
            )
            return (
                ValidatedAgentResult(agent_name="report", status="malformed", errors=[msg]),
                None,
                None,
                None,
            )

        try:
            parsed = UsabilityReportOutput.model_validate(payload)
        except ValidationError as exc:
            msg = f"Malformed Report Agent schema output: {exc}"
            errors.append(
                ValidationErrorDetail(
                    code="malformed_response", agent_name="report", message=msg
                )
            )
            return (
                ValidatedAgentResult(agent_name="report", status="malformed", errors=[msg]),
                None,
                None,
                None,
            )

        return (
            ValidatedAgentResult(
                agent_name="report",
                status="completed",
                score=exec_score,
                summary=parsed.final_conclusion,
                findings_count=parsed.executive_summary.total_issues,
            ),
            exec_score,
            parsed.executive_summary.classification,
            parsed.executive_summary.total_issues,
        )

    @staticmethod
    def _check_consistency(
        *,
        agent_results: dict[str, ValidatedAgentResult],
        eval_score: int | None,
        eval_classification: str | None,
        eval_issues: list[ValidatedIssue],
        report_score: int | None,
        report_classification: str | None,
        report_total: int | None,
        inconsistencies: list[str],
        errors: list[ValidationErrorDetail],
    ) -> None:
        """Detect logical contradictions across scores, counts, and agent states."""
        if eval_score is not None and eval_classification is not None:
            expected_class = classify_score(eval_score)
            if eval_classification != expected_class:
                msg = (
                    f"Score/classification mismatch in Evaluation Agent: score={eval_score} "
                    f"implies '{expected_class}', got '{eval_classification}'."
                )
                inconsistencies.append(msg)
                errors.append(
                    ValidationErrorDetail(
                        code="inconsistent_result",
                        agent_name="evaluation",
                        field="classification",
                        message=msg,
                    )
                )

        if eval_score is not None and report_score is not None and eval_score != report_score:
            msg = (
                f"Score mismatch between Evaluation Agent ({eval_score}) and "
                f"Report Agent ({report_score})."
            )
            inconsistencies.append(msg)
            errors.append(
                ValidationErrorDetail(
                    code="inconsistent_result",
                    agent_name="report",
                    field="executive_summary.overall_score",
                    message=msg,
                )
            )

        if (
            eval_classification is not None
            and report_classification is not None
            and eval_classification != report_classification
        ):
            msg = (
                f"Classification mismatch between Evaluation Agent ({eval_classification}) "
                f"and Report Agent ({report_classification})."
            )
            inconsistencies.append(msg)
            errors.append(
                ValidationErrorDetail(
                    code="inconsistent_result",
                    agent_name="report",
                    field="executive_summary.classification",
                    message=msg,
                )
            )

        if (
            agent_results["evaluation"].status == "completed"
            and report_total is not None
            and report_total != len(eval_issues)
        ):
            msg = (
                f"Issue count mismatch: Report claims {report_total} total issues, "
                f"Evaluation validated {len(eval_issues)}."
            )
            inconsistencies.append(msg)
            errors.append(
                ValidationErrorDetail(
                    code="inconsistent_result",
                    agent_name="report",
                    field="executive_summary.total_issues",
                    message=msg,
                )
            )

        if eval_score == 100 and any(
            i.severity in {"critical", "high"} and i.verification_status == "Verified"
            for i in eval_issues
        ):
            msg = "Inconsistent evaluation: overall_score is 100 despite verified Critical/High issues."
            inconsistencies.append(msg)
            errors.append(
                ValidationErrorDetail(
                    code="inconsistent_result",
                    agent_name="evaluation",
                    field="overall_score",
                    message=msg,
                )
            )

    @staticmethod
    def _determine_validation_status(
        *,
        agent_results: dict[str, ValidatedAgentResult],
        overall_score: int | None,
        errors: list[ValidationErrorDetail],
    ) -> OverallValidationStatus:
        """Compute 'valid', 'partial', or 'invalid' honestly from agent and error states."""
        core_ok = (
            agent_results["perception"].status == "completed"
            and agent_results["evaluation"].status == "completed"
            and agent_results["report"].status == "completed"
            and overall_score is not None
        )
        specialists_completed = sum(
            1 for name in _SPECIALIST_AGENTS if agent_results[name].status == "completed"
        )
        has_errors = any(err.severity == "error" for err in errors)
        has_warnings = any(err.severity == "warning" for err in errors)

        if not core_ok or specialists_completed == 0:
            return "invalid"
        if has_errors or has_warnings or specialists_completed < len(_SPECIALIST_AGENTS):
            return "partial"
        return "valid"
