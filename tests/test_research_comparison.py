"""Phase 14 tests for AI vs Human Expert comparison, confusion matrix, Kappa, and research reports."""

from __future__ import annotations

import json
from pathlib import Path

from evaluation.comparison import (
    EvaluationComparison,
    compute_cohens_kappa,
    compute_fleiss_kappa,
    load_evaluation_dataset,
)
from reports.research_report import (
    TestingSummarySnapshot,
    build_final_research_report,
    save_research_reports,
)
from schemas.research import (
    AISampleSummary,
    DatasetEvaluationSample,
    ExpertFindingAnnotation,
    HumanExpertEvaluation,
)


def test_pending_experiment_when_no_real_human_annotations_exist() -> None:
    """Dataset manifest without human annotations must return experiment_status='pending' honestly."""
    manifest = (
        Path(__file__).resolve().parent.parent
        / "data"
        / "evaluation_dataset"
        / "dataset_manifest.json"
    )
    samples = load_evaluation_dataset(manifest)
    assert len(samples) == 4

    result = EvaluationComparison().compare(samples)
    assert result.experiment_status == "pending"
    assert result.evaluated_screenshots == 4
    assert result.screenshots_with_both_ai_and_human == 0
    assert result.classification_metrics is None
    assert result.mae is None


def test_comparison_metrics_confusion_matrix_and_kappa_with_expert_annotations(
    tmp_path: Path,
) -> None:
    """Verify Precision, Recall, F1, MAE, 4x4 Confusion Matrix, Kappa, and JSON/HTML export."""
    samples = [
        DatasetEvaluationSample(
            screenshot_id="s1",
            screenshot_path="data/examples/login-page-example-elearning-website.png",
            interface_type="login",
            ai_evaluation=AISampleSummary(
                overall_score=80,
                findings=[
                    ExpertFindingAnnotation(
                        finding_id="AI-1",
                        category="Accessibility",
                        description="Low contrast placeholder text on email input field",
                        component="Email input",
                        severity="high",
                        recommendation="Increase contrast.",
                    ),
                    ExpertFindingAnnotation(
                        finding_id="AI-2",
                        category="Usability",
                        description="Extra decorative footer banner",
                        component="Footer",
                        severity="low",
                        recommendation="Simplify footer.",
                    ),
                ],
            ),
            human_evaluations=[
                HumanExpertEvaluation(
                    expert_id="expert-1",
                    screenshot_id="s1",
                    overall_score=76,
                    findings=[
                        ExpertFindingAnnotation(
                            finding_id="H1-1",
                            category="Accessibility",
                            description="Low contrast placeholder text inside email input field",
                            component="Email input",
                            severity="high",
                            recommendation="Use darker label text.",
                        ),
                        ExpertFindingAnnotation(
                            finding_id="H1-2",
                            category="Heuristic",
                            description="Password complexity rules are not shown inline",
                            component="Password input",
                            severity="medium",
                            recommendation="Display password rules.",
                        ),
                    ],
                ),
                HumanExpertEvaluation(
                    expert_id="expert-2",
                    screenshot_id="s1",
                    overall_score=78,
                    findings=[
                        ExpertFindingAnnotation(
                            finding_id="H2-1",
                            category="Accessibility",
                            description="Low contrast placeholder text on email input",
                            component="Email input",
                            severity="high",
                            recommendation="Add high contrast label.",
                        ),
                    ],
                ),
            ],
        ),
        DatasetEvaluationSample(
            screenshot_id="s2",
            screenshot_path="data/test_dataset/dashboard_good.png",
            interface_type="dashboard",
            ai_evaluation=AISampleSummary(overall_score=92, findings=[]),
            human_evaluations=[
                HumanExpertEvaluation(
                    expert_id="expert-1", screenshot_id="s2", overall_score=90, findings=[]
                ),
                HumanExpertEvaluation(
                    expert_id="expert-2", screenshot_id="s2", overall_score=88, findings=[]
                ),
            ],
        ),
    ]

    result = EvaluationComparison().compare(samples)
    assert result.experiment_status == "completed"
    assert result.screenshots_with_both_ai_and_human == 2
    assert result.num_human_experts == 2

    # On s1: AI-1 matches deduplicated H1-1/H2-1 (TP=1); AI-2 unmatched (FP=1); H1-2 unmatched (FN=1).
    cm = result.classification_metrics
    assert cm is not None
    assert cm.true_positives == 1
    assert cm.false_positives == 1
    assert cm.false_negatives == 1
    assert cm.precision == 0.5
    assert cm.recall == 0.5
    assert cm.f1_score == 0.5

    # Score MAE: s1 |80 - 77| = 3.0; s2 |92 - 89| = 3.0 -> MAE = 3.0
    assert result.mae == 3.0
    assert result.severity_confusion_matrix is not None
    assert result.severity_confusion_matrix.matrix["high"]["high"] == 1
    assert result.severity_confusion_matrix.exact_agreement_rate == 1.0

    # Both experts rated s1='good' (76, 78) and s2='excellent' (90) vs 'good' (88)
    assert result.expert_agreement.cohens_kappa is not None
    assert result.expert_agreement.fleiss_kappa is not None

    research_report = build_final_research_report(
        result,
        TestingSummarySnapshot(
            total_tests=100, passed_tests=96, failed_tests=0, skipped_tests=4, coverage_percent=85.0
        ),
    )
    json_path, html_path = save_research_reports(research_report, output_dir=tmp_path)
    assert json_path.exists() and html_path.exists()
    assert json.loads(json_path.read_text(encoding="utf-8"))["ai_vs_human_comparison"]["mae"] == 3.0
    assert "Final Research Report" in html_path.read_text(encoding="utf-8")


def test_kappa_formulas_directly() -> None:
    """Verify Cohen's Kappa and Fleiss' Kappa calculations on controlled categorical ratings."""
    kappa_2 = compute_cohens_kappa(
        ["low", "medium", "high", "low"],
        ["low", "medium", "high", "medium"],
        ["low", "medium", "high"],
    )
    assert kappa_2 is not None and 0.5 <= kappa_2 <= 1.0

    fleiss = compute_fleiss_kappa(
        [
            [3, 0, 0],
            [0, 3, 0],
            [0, 0, 3],
            [2, 1, 0],
        ]
    )
    assert fleiss is not None and fleiss > 0.5
