"""Phase 12: Pydantic schemas for validated JSON and HTML evaluation reports."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from schemas.evaluation import EvaluationFinding, PrioritizedRecommendation
from schemas.validation import (
    OverallValidationStatus,
    ValidatedAgentResult,
    ValidationErrorDetail,
)


class JsonEvaluationReport(BaseModel):
    """Structured final JSON usability evaluation report validated with Pydantic."""

    evaluation_id: str = Field(..., min_length=1)
    mode: str = Field(default="screenshot_only")
    target_url: str | None = None
    screenshot_info: dict[str, Any] = Field(default_factory=dict)
    evaluation_date: str = Field(..., min_length=1)
    overall_score: int | None = Field(default=None, ge=0, le=100)
    classification: str | None = None
    individual_agent_results: dict[str, ValidatedAgentResult] = Field(
        default_factory=dict
    )
    detected_ui_components: dict[str, Any] = Field(default_factory=dict)
    usability_issues: list[EvaluationFinding] = Field(default_factory=list)
    accessibility_issues: list[EvaluationFinding] = Field(default_factory=list)
    consistency_issues: list[EvaluationFinding] = Field(default_factory=list)
    heuristic_findings: list[EvaluationFinding] = Field(default_factory=list)
    interaction_findings: list[EvaluationFinding] = Field(default_factory=list)
    severity_levels: dict[str, int] = Field(default_factory=dict)
    recommendations: list[PrioritizedRecommendation] = Field(default_factory=list)
    validation_status: OverallValidationStatus
    validation_errors: list[ValidationErrorDetail] = Field(default_factory=list)
    executive_summary: str = Field(default="")
    final_conclusion: str = Field(default="")
