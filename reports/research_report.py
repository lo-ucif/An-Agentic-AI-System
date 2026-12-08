"""Phase 14: Final research evaluation report generator (JSON & standalone HTML)."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from schemas.research import ComparisonExperimentResult

DEFAULT_RESEARCH_REPORT_DIR = (
    Path(__file__).resolve().parent.parent / "reports" / "research"
)


class TestingSummarySnapshot(BaseModel):
    """Summary of automated test results embedded into the final research report."""

    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    skipped_tests: int = 0
    coverage_percent: float | None = None
    execution_time_seconds: float | None = None
    known_limitations: list[str] = Field(default_factory=list)


class FinalResearchReport(BaseModel):
    """Complete 13-section research report for Phase 14."""

    generated_at: str
    introduction: str
    experimental_methodology: str
    dataset_description: str
    testing_results: TestingSummarySnapshot
    human_expert_evaluation: str
    ai_vs_human_comparison: ComparisonExperimentResult
    results_analysis: str
    limitations: list[str]
    conclusion: str


def build_final_research_report(
    comparison: ComparisonExperimentResult,
    testing_summary: TestingSummarySnapshot | None = None,
) -> FinalResearchReport:
    """Build a structured 13-section research report from real experimental data."""
    test_snap = testing_summary or TestingSummarySnapshot()
    is_pending = comparison.experiment_status == "pending"

    if is_pending:
        expert_text = (
            f"Experiment status is currently PENDING. {comparison.evaluated_screenshots} "
            "dataset sample slot(s) are prepared, and real independent human expert annotations "
            "must be added without exposing AI outputs beforehand."
        )
        analysis_text = (
            "Quantitative comparison metrics (Precision, Recall, F1-Score, MAE, and Severity "
            "Confusion Matrix) remain awaiting real human expert annotations."
        )
        conclusion_text = (
            "The automated multi-agent evaluation pipeline, validation layer, reporting engine, "
            "and AI-vs-Human comparison framework are operational; next step is collecting "
            "independent annotations from UX experts on the prepared dataset."
        )
    else:
        cm = comparison.classification_metrics
        expert_text = (
            f"Evaluated {comparison.screenshots_with_both_ai_and_human} paired screenshot(s) "
            f"using {comparison.num_human_experts} independent human expert annotator(s)."
        )
        analysis_text = (
            f"Across {comparison.screenshots_with_both_ai_and_human} paired sample(s), the AI "
            f"achieved Precision={cm.precision if cm else 0:.3f}, Recall={cm.recall if cm else 0:.3f}, "
            f"F1-Score={cm.f1_score if cm else 0:.3f}, and score MAE={comparison.mae}."
        )
        conclusion_text = (
            f"Experimental comparison completed ({comparison.summary}). Review severity mismatches "
            "and unmatched false positives/negatives to refine agent prompts and thresholds."
        )

    return FinalResearchReport(
        generated_at=datetime.now(timezone.utc).isoformat(),
        introduction=(
            "This study evaluates the reliability and accuracy of an Agentic AI System for "
            "Automatic Usability Evaluation of Graphical User Interfaces combining Vision LLMs, "
            "Tesseract OCR, LangGraph orchestration, Playwright simulation, and Pydantic validation."
        ),
        experimental_methodology=(
            "Independent human UX experts evaluate each UI screenshot using the same criteria "
            "(Usability, Accessibility, Consistency, Nielsen's 10 Heuristics, Severity, Score 0-100) "
            "without viewing AI outputs. Findings are matched 1-to-1 by category, component, and "
            "description similarity."
        ),
        dataset_description=(
            f"Dataset contains {comparison.evaluated_screenshots} UI sample(s) spanning login, "
            "dashboard, e-commerce, and form interfaces with good and poor usability cases."
        ),
        testing_results=test_snap,
        human_expert_evaluation=expert_text,
        ai_vs_human_comparison=comparison,
        results_analysis=analysis_text,
        limitations=comparison.limitations + test_snap.known_limitations,
        conclusion=conclusion_text,
    )


def save_research_reports(
    report: FinalResearchReport,
    output_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Export the Phase 14 research report as JSON and standalone HTML."""
    target_dir = output_dir or DEFAULT_RESEARCH_REPORT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    json_path = target_dir / "research_report.json"
    html_path = target_dir / "research_report.html"

    json_path.write_text(
        json.dumps(report.model_dump(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    comp = report.ai_vs_human_comparison
    cm = comp.classification_metrics
    esc = lambda v: html.escape("" if v is None else str(v), quote=True)

    html_content = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>AI vs Human Expert Evaluation Research Report</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #f8fafc; color: #0f172a; margin: 0; padding: 24px; line-height: 1.6; }}
    .wrap {{ max-width: 980px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }}
    .hero {{ background: #0f766e; color: #fff; border-radius: 14px; padding: 24px; }}
    .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 20px; }}
    h1 {{ margin: 0 0 6px; font-size: 24px; }}
    h2 {{ margin: 0 0 10px; font-size: 16px; color: #0f766e; }}
    .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }}
    .kpi {{ background: #f0fdfa; border: 1px solid #ccfbf1; border-radius: 10px; padding: 12px; }}
    .kpi strong {{ display: block; font-size: 20px; color: #0f766e; }}
    @media print {{ body {{ background: #fff; padding: 0; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <h1>Final Research Report: AI vs Human Expert Usability Evaluation</h1>
      <p>Generated: {esc(report.generated_at)} &bull; Status: {esc(comp.experiment_status.upper())}</p>
    </div>
    <div class="card"><h2>1. Introduction</h2><p>{esc(report.introduction)}</p></div>
    <div class="card"><h2>2. Experimental Methodology</h2><p>{esc(report.experimental_methodology)}</p></div>
    <div class="card"><h2>3. Dataset Description</h2><p>{esc(report.dataset_description)}</p></div>
    <div class="card"><h2>4. Testing Results</h2>
      <p>Total: {esc(report.testing_results.total_tests)} | Passed: {esc(report.testing_results.passed_tests)} | Failed: {esc(report.testing_results.failed_tests)} | Skipped: {esc(report.testing_results.skipped_tests)} | Coverage: {esc(report.testing_results.coverage_percent)}%</p>
    </div>
    <div class="card"><h2>5. Human Expert Evaluation</h2><p>{esc(report.human_expert_evaluation)}</p></div>
    <div class="card"><h2>6–10. AI vs Human Comparison Metrics</h2>
      <div class="kpis">
        <div class="kpi"><span>Precision</span><strong>{esc(cm.precision if cm else 'Pending')}</strong></div>
        <div class="kpi"><span>Recall</span><strong>{esc(cm.recall if cm else 'Pending')}</strong></div>
        <div class="kpi"><span>F1-Score</span><strong>{esc(cm.f1_score if cm else 'Pending')}</strong></div>
        <div class="kpi"><span>Score MAE</span><strong>{esc(comp.mae if comp.mae is not None else 'Pending')}</strong></div>
        <div class="kpi"><span>Severity Agreement</span><strong>{esc(comp.severity_confusion_matrix.exact_agreement_rate if comp.severity_confusion_matrix else 'Pending')}</strong></div>
      </div>
    </div>
    <div class="card"><h2>11. Results Analysis</h2><p>{esc(report.results_analysis)}</p></div>
    <div class="card"><h2>12. Limitations</h2><ul>{''.join(f'<li>{esc(l)}</li>' for l in report.limitations)}</ul></div>
    <div class="card"><h2>13. Conclusion</h2><p>{esc(report.conclusion)}</p></div>
  </div>
</body>
</html>
"""
    html_path.write_text(html_content, encoding="utf-8")
    return json_path, html_path
