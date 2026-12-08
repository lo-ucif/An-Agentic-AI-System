"""Phase 14: Pydantic schemas for human expert annotations and AI comparison metrics."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from schemas.validation import NormalizedSeverity


class ExpertFindingAnnotation(BaseModel):
    """Single usability finding recorded independently by a human UX expert."""

    finding_id: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    component: str = Field(..., min_length=1)
    severity: NormalizedSeverity
    heuristic_or_criterion: str | None = None
    recommendation: str = Field(..., min_length=1)


class HumanExpertEvaluation(BaseModel):
    """Independent human expert usability evaluation for one UI screenshot."""

    expert_id: str = Field(..., min_length=1)
    screenshot_id: str = Field(..., min_length=1)
    overall_score: int = Field(..., ge=0, le=100)
    findings: list[ExpertFindingAnnotation] = Field(default_factory=list)
    notes: str | None = None
    evaluated_independently: bool = True


class AISampleSummary(BaseModel):
    """AI evaluation findings and score for a single dataset sample."""

    overall_score: int | None = Field(default=None, ge=0, le=100)
    findings: list[ExpertFindingAnnotation] = Field(default_factory=list)


class DatasetEvaluationSample(BaseModel):
    """Single UI screenshot sample linking AI results and independent human annotations."""

    screenshot_id: str = Field(..., min_length=1)
    screenshot_path: str = Field(..., min_length=1)
    interface_type: Literal["login", "dashboard", "ecommerce", "form", "other"] = "other"
    quality_profile: Literal["good_usability", "poor_usability", "mixed", "unclassified"] = "unclassified"
    ai_evaluation: AISampleSummary | None = None
    human_evaluations: list[HumanExpertEvaluation] = Field(default_factory=list)


class MatchingRulesConfig(BaseModel):
    """Configurable matching rules between AI findings and human expert annotations."""

    require_same_category: bool = True
    require_same_severity: bool = False
    match_component: bool = True
    min_description_similarity: float = Field(default=0.25, ge=0.0, le=1.0)


class ScoreDifferenceRecord(BaseModel):
    """Per-screenshot AI vs Human average score delta."""

    screenshot_id: str
    ai_score: float
    human_average_score: float
    difference: float
    absolute_error: float


class ClassificationMetrics(BaseModel):
    """Precision, Recall, F1-Score and TP/FP/FN counts."""

    true_positives: int = 0
    false_positives: int = 0
    false_negatives: int = 0
    precision: float = 0.0
    recall: float = 0.0
    f1_score: float = 0.0


class SeverityConfusionMatrix(BaseModel):
    """4x4 confusion matrix (human ground truth rows x AI predicted columns)."""

    labels: list[NormalizedSeverity] = Field(
        default_factory=lambda: ["low", "medium", "high", "critical"]
    )
    matrix: dict[str, dict[str, int]] = Field(default_factory=dict)
    matched_count: int = 0
    exact_agreement_rate: float = 0.0


class ExpertAgreementMetrics(BaseModel):
    """Inter-rater agreement statistics across human expert annotators."""

    cohens_kappa: float | None = None
    fleiss_kappa: float | None = None
    num_experts: int = 0
    notes: str = ""


class ComparisonExperimentResult(BaseModel):
    """Complete Phase 14 AI vs Human Expert comparison output."""

    experiment_status: Literal["completed", "pending"]
    evaluated_screenshots: int = 0
    screenshots_with_both_ai_and_human: int = 0
    num_human_experts: int = 0
    matching_rules: MatchingRulesConfig = Field(default_factory=MatchingRulesConfig)
    classification_metrics: ClassificationMetrics | None = None
    ai_average_score: float | None = None
    human_average_score: float | None = None
    mae: float | None = None
    score_differences: list[ScoreDifferenceRecord] = Field(default_factory=list)
    severity_confusion_matrix: SeverityConfusionMatrix | None = None
    expert_agreement: ExpertAgreementMetrics = Field(
        default_factory=ExpertAgreementMetrics
    )
    limitations: list[str] = Field(default_factory=list)
    summary: str
