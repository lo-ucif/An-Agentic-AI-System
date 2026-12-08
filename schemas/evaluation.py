"""Pydantic schemas for specialist evaluation, aggregation, and report agents."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from services.schemas import ConfidenceLevel, VerificationStatus

EvaluationSeverity = Literal["Critical", "High", "Medium", "Low"]
ScoreClassification = Literal["Excellent", "Good", "Medium", "Poor"]


class EvaluationFinding(BaseModel):
    """Structured usability/accessibility/consistency/heuristic finding."""

    issue_id: str = Field(..., min_length=1, description="Unique finding identifier.")
    title: str = Field(..., min_length=1, description="Short descriptive title of the issue.")
    description: str = Field(..., min_length=1, description="Explanation of defect and impact.")
    evidence: str = Field(..., min_length=1, description="Observed evidence from Perception/OCR.")
    severity: EvaluationSeverity = Field(..., description="Critical, High, Medium, or Low.")
    recommendation: str = Field(..., min_length=1, description="Concrete actionable solution.")
    confidence: ConfidenceLevel = Field(..., description="High, Medium, or Low.")
    verification_status: VerificationStatus = Field(
        ...,
        description="Verified, Possible Issue, Unverified, or Rejected.",
    )
    category: str | None = Field(default=None, description="Evaluation category or heuristic.")
    affected_element: str | None = Field(
        default=None,
        description="Affected UI element ID or component label.",
    )


class AgentEvaluationOutput(BaseModel):
    """Structured output returned by each specialist evaluation agent."""

    agent_name: str = Field(..., min_length=1, description="Name of the evaluation agent.")
    summary: str = Field(..., min_length=1, description="Concise agent-level evaluation summary.")
    findings: list[EvaluationFinding] = Field(
        default_factory=list,
        description="Findings identified by this agent.",
    )


class PrioritizedRecommendation(BaseModel):
    """Prioritized remediation item linked to validated issues."""

    id: str = Field(..., min_length=1, description="Recommendation ID (e.g., 'REC-001').")
    title: str = Field(..., min_length=1, description="Recommendation title.")
    priority: EvaluationSeverity = Field(..., description="Critical, High, Medium, or Low.")
    description: str = Field(..., min_length=1, description="Concrete implementation fix.")
    related_issue_ids: list[str] = Field(
        default_factory=list,
        description="Validated issue IDs addressed by this recommendation.",
    )
    expected_impact: str | None = Field(
        default=None,
        description="Expected improvement in usability or accessibility.",
    )


class AggregatedEvaluationOutput(BaseModel):
    """Aggregated, deduplicated, and scored output from the Evaluation Agent."""

    overall_score: int = Field(..., ge=0, le=100, description="Overall usability score (0-100).")
    classification: ScoreClassification = Field(
        ...,
        description="Excellent, Good, Medium, or Poor.",
    )
    general_evaluation: str = Field(
        ...,
        min_length=1,
        description="Overall cross-agent evaluation summary.",
    )
    validated_issues: list[EvaluationFinding] = Field(
        default_factory=list,
        description="Deduplicated and evidence-validated usability issues.",
    )
    recommendations: list[PrioritizedRecommendation] = Field(
        default_factory=list,
        description="Prioritized recommendations mapped to validated issues.",
    )
    duplicates_merged: list[str] = Field(
        default_factory=list,
        description="Audit notes on merged duplicate findings.",
    )
    rejected_claims: list[str] = Field(
        default_factory=list,
        description="Audit notes on unsupported claims removed during validation.",
    )


class ExecutiveSummary(BaseModel):
    """Executive summary metrics for the final usability evaluation report."""

    overall_score: int = Field(..., ge=0, le=100)
    classification: ScoreClassification
    general_evaluation: str = Field(..., min_length=1)
    total_issues: int = Field(..., ge=0)
    critical_issues: int = Field(..., ge=0)
    high_issues: int = Field(..., ge=0)
    medium_issues: int = Field(..., ge=0)
    low_issues: int = Field(..., ge=0)


class SeverityClassificationSummary(BaseModel):
    """Breakdown of validated findings across severity levels."""

    total_issues: int = Field(default=0, ge=0)
    critical: int = Field(default=0, ge=0)
    high: int = Field(default=0, ge=0)
    medium: int = Field(default=0, ge=0)
    low: int = Field(default=0, ge=0)


class UsabilityReportOutput(BaseModel):
    """Comprehensive final usability evaluation report produced by the Report Agent."""

    report_title: str = Field(default="Usability Evaluation Report", min_length=1)
    general_overview: str = Field(
        default="",
        description="General overview of the evaluated interface and evaluation context.",
    )
    ui_components: dict[str, Any] = Field(
        default_factory=dict,
        description="Structured inventory summary of detected UI components.",
    )
    usability_findings: list[EvaluationFinding] = Field(
        default_factory=list,
        description="Findings from the Usability Agent.",
    )
    accessibility_findings: list[EvaluationFinding] = Field(
        default_factory=list,
        description="Findings from the Accessibility Agent.",
    )
    consistency_findings: list[EvaluationFinding] = Field(
        default_factory=list,
        description="Findings from the Consistency Agent.",
    )
    heuristic_evaluation: list[EvaluationFinding] = Field(
        default_factory=list,
        description="Findings from the Heuristic Evaluation Agent.",
    )
    interaction_findings: list[EvaluationFinding] = Field(
        default_factory=list,
        description="Behavioral findings from Playwright interaction simulation, if run.",
    )
    severity_classification: SeverityClassificationSummary = Field(
        default_factory=SeverityClassificationSummary,
        description="Issue counts grouped by severity level.",
    )
    recommendations: list[PrioritizedRecommendation] = Field(
        default_factory=list,
        description="Prioritized improvement recommendations.",
    )
    overall_score: int = Field(default=0, ge=0, le=100)
    classification: ScoreClassification = Field(default="Medium")
    executive_summary: ExecutiveSummary
    strengths: list[str] = Field(
        default_factory=list,
        description="Observed strengths of the analyzed graphical interface.",
    )
    final_conclusion: str = Field(
        ...,
        min_length=1,
        description="Concise final conclusion on interface usability.",
    )
    markdown_report: str = Field(
        ...,
        min_length=1,
        description="Full stakeholder-ready Markdown usability report.",
    )
