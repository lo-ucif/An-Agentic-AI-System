"""Phase 13 & 14 report writer generating testing_report.json and research reports from real metrics."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from evaluation.comparison import EvaluationComparison, load_evaluation_dataset
from reports.research_report import (
    TestingSummarySnapshot,
    build_final_research_report,
    save_research_reports,
)

BASE_DIR = Path(__file__).resolve().parent.parent


def generate_testing_and_research_reports(
    *,
    backend_total: int,
    backend_passed: int,
    backend_failed: int,
    backend_skipped: int,
    backend_duration_seconds: float,
    frontend_total: int,
    frontend_passed: int,
    frontend_failed: int,
    frontend_duration_seconds: float,
    coverage_json_path: Path | None = None,
    detected_bugs: list[str] | None = None,
    known_limitations: list[str] | None = None,
) -> dict[str, Any]:
    """Build and save reports/testing_report.json and Phase 14 research JSON/HTML reports."""
    cov_path = coverage_json_path or (BASE_DIR / "reports" / "coverage.json")
    coverage_percent: float | None = None
    if cov_path.exists():
        cov_data = json.loads(cov_path.read_text(encoding="utf-8"))
        coverage_percent = round(float(cov_data["totals"]["percent_covered"]), 2)

    total_tests = backend_total + frontend_total
    passed_tests = backend_passed + frontend_passed
    failed_tests = backend_failed + frontend_failed
    skipped_tests = backend_skipped
    total_time = round(backend_duration_seconds + frontend_duration_seconds, 2)

    bugs = detected_bugs or []
    limitations = known_limitations or []

    testing_payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_tests": total_tests,
        "passed_tests": passed_tests,
        "failed_tests": failed_tests,
        "skipped_tests": skipped_tests,
        "coverage_percent": coverage_percent,
        "execution_time_seconds": total_time,
        "suites": {
            "backend_pytest": {
                "total": backend_total,
                "passed": backend_passed,
                "failed": backend_failed,
                "skipped": backend_skipped,
                "duration_seconds": backend_duration_seconds,
            },
            "frontend_vitest": {
                "total": frontend_total,
                "passed": frontend_passed,
                "failed": frontend_failed,
                "duration_seconds": frontend_duration_seconds,
            },
        },
        "detected_bugs": bugs,
        "known_limitations": limitations,
    }

    testing_report_path = BASE_DIR / "reports" / "testing_report.json"
    testing_report_path.parent.mkdir(parents=True, exist_ok=True)
    testing_report_path.write_text(
        json.dumps(testing_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    manifest_path = BASE_DIR / "data" / "evaluation_dataset" / "dataset_manifest.json"
    samples = load_evaluation_dataset(manifest_path)
    comparison = EvaluationComparison().compare(samples)

    research_report = build_final_research_report(
        comparison,
        TestingSummarySnapshot(
            total_tests=total_tests,
            passed_tests=passed_tests,
            failed_tests=failed_tests,
            skipped_tests=skipped_tests,
            coverage_percent=coverage_percent,
            execution_time_seconds=total_time,
            known_limitations=limitations,
        ),
    )
    res_json_path, res_html_path = save_research_reports(research_report)

    return {
        "testing_report_path": str(testing_report_path),
        "research_json_path": str(res_json_path),
        "research_html_path": str(res_html_path),
        "coverage_percent": coverage_percent,
    }
