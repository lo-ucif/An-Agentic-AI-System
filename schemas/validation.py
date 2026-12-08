"""Phase 10: Pydantic schemas for multi-agent validation outputs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

NormalizedSeverity = Literal["low", "medium", "high", "critical"]
NormalizedConfidence = Literal["low", "medium", "high"]
AgentExecutionStatus = Literal["completed", "failed", "pending", "missing", "malformed"]
OverallValidationStatus = Literal["valid", "partial", "invalid"]

ValidationErrorCode = Literal[
    "missing_result",
    "malformed_response",
    "invalid_field",
    "invalid_score",
    "invalid_severity",
    "failed_agent",
    "duplicate_issue",
    "inconsistent_result",
]


class ValidatedIssue(BaseModel):
    """Normalized and validated usability finding across agents."""

    issue_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    evidence: str = Field(..., min_length=1)
    severity: NormalizedSeverity
    recommendation: str = Field(..., min_length=1)
    confidence: NormalizedConfidence
    verification_status: str = Field(..., min_length=1)
    category: str | None = None
    affected_element: str | None = None
    source_agents: list[str] = Field(default_factory=list)


class ValidatedAgentResult(BaseModel):
    """Validation outcome for a single agent in the 7-agent pipeline."""

    agent_name: str = Field(..., min_length=1)
    status: AgentExecutionStatus
    score: int | None = Field(default=None, ge=0, le=100)
    summary: str | None = None
    findings_count: int = Field(default=0, ge=0)
    issues: list[ValidatedIssue] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    raw_present: bool = True


class ValidationErrorDetail(BaseModel):
    """Structured error or warning recorded during Phase 10 validation."""

    code: ValidationErrorCode
    agent_name: str | None = None
    field: str | None = None
    message: str = Field(..., min_length=1)
    severity: Literal["error", "warning"] = "error"


class ValidatedEvaluationResult(BaseModel):
    """Top-level validated evaluation object returned by EvaluationValidator."""

    evaluation_id: str = Field(..., min_length=1)
    validation_status: OverallValidationStatus
    agent_results: dict[str, ValidatedAgentResult] = Field(default_factory=dict)
    overall_score: int | None = Field(default=None, ge=0, le=100)
    issues: list[ValidatedIssue] = Field(default_factory=list)
    validation_errors: list[ValidationErrorDetail] = Field(default_factory=list)
    duplicates_removed: int = Field(default=0, ge=0)
    inconsistencies_detected: list[str] = Field(default_factory=list)
    missing_agents: list[str] = Field(default_factory=list)
    failed_agents: list[str] = Field(default_factory=list)
