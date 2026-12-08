"""Phase 13 FastAPI REST endpoint & End-to-End Scenarios A, B, C, D tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

import app as app_module
from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    EvaluationFinding,
    ExecutiveSummary,
    PrioritizedRecommendation,
    UsabilityReportOutput,
)
from schemas.perception import DetectedComponent, PerceptionOutput
from services.evaluation_store import EvaluationStore, run_evaluation_job
from tests.test_playwright_interaction import local_test_site_url  # noqa: F401

REAL_LOGIN_SCREENSHOT = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "examples"
    / "login-page-example-elearning-website.png"
)


def _stub_workflow_runner(
    image_path: str | Path,
    *,
    target_url: str | None = None,
    mode: str = "screenshot_only",
    interaction_output_dir: str | Path | None = None,
    ocr_result: Any = None,
) -> dict[str, Any]:
    """Deterministic stub workflow runner avoiding live LLM API credit spend."""
    perception = PerceptionOutput(
        screen_summary="Login interface",
        apparent_domain="E-learning",
        theme_appearance="light",
        layout_description="Centered card",
        visual_hierarchy="Heading then CTA",
        buttons=[
            DetectedComponent(
                element_id="BTN-001",
                component_type="button",
                label="Sign in",
                region="Center",
            )
        ],
    )
    finding = EvaluationFinding(
        issue_id="ACC-001",
        title="Low contrast placeholder",
        description="Placeholder text appears faint.",
        evidence="Observed in INP-001.",
        severity="Medium",
        recommendation="Increase label contrast to >= 4.5:1.",
        confidence="Medium",
        verification_status="Possible Issue",
        category="Accessibility",
        affected_element="INP-001",
    )
    usability = AgentEvaluationOutput(agent_name="Usability Agent", summary="Clear flow", findings=[])
    accessibility = AgentEvaluationOutput(
        agent_name="Accessibility Agent", summary="Placeholder contrast", findings=[finding]
    )
    consistency = AgentEvaluationOutput(
        agent_name="Consistency Agent", summary="Consistent controls", findings=[]
    )
    heuristic = AgentEvaluationOutput(
        agent_name="Heuristic Evaluation Agent", summary="H6/H10 compliant", findings=[]
    )
    evaluation = AggregatedEvaluationOutput(
        overall_score=96,
        classification="Excellent",
        general_evaluation="Strong login usability with one contrast verification item.",
        validated_issues=[finding],
        recommendations=[
            PrioritizedRecommendation(
                id="REC-001",
                title="Verify placeholder contrast",
                priority="Medium",
                description="Use accessible label colors.",
                related_issue_ids=["ACC-001"],
            )
        ],
    )
    report = UsabilityReportOutput(
        executive_summary=ExecutiveSummary(
            overall_score=96,
            classification="Excellent",
            general_evaluation="Strong login usability with one contrast verification item.",
            total_issues=1,
            critical_issues=0,
            high_issues=0,
            medium_issues=1,
            low_issues=0,
        ),
        overall_score=96,
        classification="Excellent",
        final_conclusion="Ready with minor label contrast check.",
        markdown_report="# Usability Evaluation Report",
    )
    statuses = {
        "perception": "Completed",
        "usability": "Completed",
        "accessibility": "Completed",
        "consistency": "Completed",
        "heuristic": "Completed",
        "evaluation": "Completed",
        "report": "Completed",
    }
    return {
        "mode": mode,
        "image_path": str(image_path),
        "target_url": target_url,
        "perception": perception,
        "usability": usability,
        "accessibility": accessibility,
        "consistency": consistency,
        "heuristic": heuristic,
        "evaluation": evaluation,
        "report": report,
        "agent_statuses": statuses,
    }


@pytest.fixture
def isolated_api_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> TestClient:
    """FastAPI TestClient backed by an isolated EvaluationStore and temp report directory."""
    store = EvaluationStore()
    reports_root = tmp_path / "reports_generated"
    monkeypatch.setattr(app_module, "DEFAULT_EVALUATION_STORE", store)
    monkeypatch.setattr(app_module, "DEFAULT_REPORTS_OUTPUT_ROOT", reports_root)

    def _patched_run_job(**kwargs: Any) -> Any:
        kwargs.setdefault("reports_root", reports_root)
        kwargs.setdefault("workflow_runner", _stub_workflow_runner)
        return run_evaluation_job(**kwargs)

    monkeypatch.setattr(app_module, "run_evaluation_job", _patched_run_job)
    return TestClient(app_module.app)


def test_scenario_a_screenshot_only_evaluation_and_report_downloads(
    isolated_api_client: TestClient,
) -> None:
    """Scenario A: POST screenshot_analysis -> status -> details -> JSON & HTML downloads."""
    resp = isolated_api_client.post(
        "/api/v1/evaluations",
        data={"mode": "screenshot_analysis"},
        files={
            "file": (
                "login.png",
                REAL_LOGIN_SCREENSHOT.read_bytes(),
                "image/png",
            )
        },
    )
    assert resp.status_code == 202
    eval_id = resp.json()["evaluation_id"]

    status_resp = isolated_api_client.get(f"/api/v1/evaluations/{eval_id}/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["status"] == "completed"
    assert status_data["agent_statuses"]["perception"] == "Completed"
    assert status_data["overall_score"] == 96

    detail_resp = isolated_api_client.get(f"/api/v1/evaluations/{eval_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["validation_status"] == "valid"
    assert detail["json_report"]["overall_score"] == 96

    list_resp = isolated_api_client.get("/api/v1/evaluations")
    assert list_resp.status_code == 200
    assert list_resp.json()["total_evaluations"] == 1

    json_dl = isolated_api_client.get(f"/api/v1/evaluations/{eval_id}/report/json")
    assert json_dl.status_code == 200
    assert json_dl.json()["evaluation_id"] == eval_id

    html_dl = isolated_api_client.get(f"/api/v1/evaluations/{eval_id}/report/html")
    assert html_dl.status_code == 200
    assert "<!doctype html>" in html_dl.text.lower()
    assert eval_id in html_dl.text


def test_scenario_b_website_interaction_with_real_playwright(
    isolated_api_client: TestClient,
    local_test_site_url: str,
) -> None:
    """Scenario B: website_interaction launches real Playwright Chromium, captures screenshot, and completes."""
    resp = isolated_api_client.post(
        "/api/v1/evaluations",
        data={"mode": "website_interaction", "target_url": local_test_site_url},
    )
    assert resp.status_code == 202
    eval_id = resp.json()["evaluation_id"]

    detail = isolated_api_client.get(f"/api/v1/evaluations/{eval_id}").json()
    assert detail["interaction_result"] is not None
    assert detail["interaction_result"]["page_title"] == "Sample Usability Target"
    assert detail["json_report"]["target_url"] == local_test_site_url


def test_scenario_c_complete_evaluation_screenshot_and_url(
    isolated_api_client: TestClient,
    local_test_site_url: str,
) -> None:
    """Scenario C: complete_evaluation accepts both screenshot and website URL."""
    resp = isolated_api_client.post(
        "/api/v1/evaluations",
        data={"mode": "complete_evaluation", "target_url": local_test_site_url},
        files={
            "file": (
                "login.png",
                REAL_LOGIN_SCREENSHOT.read_bytes(),
                "image/png",
            )
        },
    )
    assert resp.status_code == 202
    eval_id = resp.json()["evaluation_id"]

    detail = isolated_api_client.get(f"/api/v1/evaluations/{eval_id}").json()
    assert detail["mode"] == "complete_evaluation"
    assert detail["screenshot_info"]["filename"] == "login.png"
    assert detail["json_report"]["overall_score"] == 96


def test_scenario_d_invalid_inputs_and_404_errors(
    isolated_api_client: TestClient,
) -> None:
    """Scenario D: invalid modes, missing files, bad extensions, and unknown IDs return 400/404."""
    r1 = isolated_api_client.post(
        "/api/v1/evaluations", data={"mode": "screenshot_analysis"}
    )
    assert r1.status_code == 400

    r2 = isolated_api_client.post(
        "/api/v1/evaluations", data={"mode": "website_interaction"}
    )
    assert r2.status_code == 400

    r3 = isolated_api_client.post(
        "/api/v1/evaluations",
        data={"mode": "screenshot_analysis"},
        files={"file": ("bad.txt", b"hello", "text/plain")},
    )
    assert r3.status_code == 400

    assert isolated_api_client.get("/api/v1/evaluations/unknown-id").status_code == 404
    assert isolated_api_client.get("/api/v1/evaluations/unknown-id/status").status_code == 404
    assert isolated_api_client.get("/api/v1/evaluations/unknown-id/report/json").status_code == 404
    assert isolated_api_client.get("/api/v1/evaluations/unknown-id/report/html").status_code == 404
