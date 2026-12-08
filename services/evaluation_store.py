"""Thread-safe evaluation run store and orchestrator bridging FastAPI, LangGraph, Validation, and Reporting."""

from __future__ import annotations

import base64
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from browser.interaction_simulator import (
    InteractionSimulator,
    InteractionSimulatorError,
)
from reports.evaluation_report import (
    DEFAULT_REPORTS_OUTPUT_ROOT,
    build_json_evaluation_report,
    save_html_evaluation_report,
    save_json_evaluation_report,
)
from schemas.interaction import InteractionSimulationResult
from schemas.report import JsonEvaluationReport
from schemas.validation import ValidatedEvaluationResult
from services.annotation_service import AnnotationServiceError, annotate_ocr_screenshot
from services.image_service import ImageServiceError, load_image_metadata
from services.ocr_service import OCRServiceError, run_ocr_pipeline
from validation.validator import EvaluationValidator
from workflows.usability_workflow import UsabilityWorkflowError, run_usability_workflow

logger = logging.getLogger(__name__)

EvaluationMode = Literal[
    "screenshot_analysis",
    "website_interaction",
    "complete_evaluation",
]
JobStatus = Literal["queued", "running", "completed", "partial", "failed"]

SEVEN_AGENT_KEYS: tuple[str, ...] = (
    "perception",
    "usability",
    "accessibility",
    "consistency",
    "heuristic",
    "evaluation",
    "report",
)


class EvaluationRecord(BaseModel):
    """Persisted record of an evaluation run exposed by FastAPI /api/v1/evaluations."""

    evaluation_id: str
    mode: EvaluationMode
    status: JobStatus
    created_at: str
    updated_at: str
    target_url: str | None = None
    screenshot_info: dict[str, Any] = Field(default_factory=dict)
    agent_statuses: dict[str, str] = Field(default_factory=dict)
    overall_score: int | None = None
    classification: str | None = None
    validation_status: str | None = None
    validated_result: ValidatedEvaluationResult | None = None
    json_report: JsonEvaluationReport | None = None
    json_report_path: str | None = None
    html_report_path: str | None = None
    ocr_result: dict[str, Any] | None = None
    annotated_image_base64: str | None = None
    interaction_result: InteractionSimulationResult | None = None
    error_message: str | None = None


class EvaluationStore:
    """In-memory thread-safe store for evaluation jobs and dashboard metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, EvaluationRecord] = {}

    def create_record(
        self,
        *,
        evaluation_id: str | None = None,
        mode: EvaluationMode,
        target_url: str | None = None,
        screenshot_info: dict[str, Any] | None = None,
    ) -> EvaluationRecord:
        eval_id = evaluation_id or f"eval-{uuid4().hex[:12]}"
        now = datetime.now(timezone.utc).isoformat()
        initial_statuses = {agent: "Pending" for agent in SEVEN_AGENT_KEYS}
        if mode in ("website_interaction", "complete_evaluation"):
            initial_statuses["playwright_interaction"] = "Pending"

        record = EvaluationRecord(
            evaluation_id=eval_id,
            mode=mode,
            status="queued",
            created_at=now,
            updated_at=now,
            target_url=target_url,
            screenshot_info=screenshot_info or {},
            agent_statuses=initial_statuses,
        )
        with self._lock:
            self._records[eval_id] = record
        return record

    def get(self, evaluation_id: str) -> EvaluationRecord | None:
        with self._lock:
            rec = self._records.get(evaluation_id)
            return rec.model_copy(deep=True) if rec else None

    def update(self, evaluation_id: str, **changes: Any) -> EvaluationRecord | None:
        with self._lock:
            existing = self._records.get(evaluation_id)
            if existing is None:
                return None
            changes["updated_at"] = datetime.now(timezone.utc).isoformat()
            updated = existing.model_copy(update=changes)
            self._records[evaluation_id] = updated
            return updated.model_copy(deep=True)

    def list_records(self) -> list[EvaluationRecord]:
        with self._lock:
            items = list(self._records.values())
        return sorted(items, key=lambda r: r.created_at, reverse=True)

    def dashboard_summary(self) -> dict[str, Any]:
        records = self.list_records()
        scores = [r.overall_score for r in records if isinstance(r.overall_score, int)]
        avg_score = round(sum(scores) / len(scores), 1) if scores else None

        critical_issues = 0
        for rec in records:
            if rec.json_report:
                critical_issues += rec.json_report.severity_levels.get("critical", 0)
            elif rec.validated_result:
                critical_issues += sum(
                    1 for i in rec.validated_result.issues if i.severity == "critical"
                )

        return {
            "total_evaluations": len(records),
            "average_usability_score": avg_score,
            "critical_issues": critical_issues,
            "evaluations": [
                {
                    "evaluation_id": r.evaluation_id,
                    "mode": r.mode,
                    "status": r.status,
                    "created_at": r.created_at,
                    "target_url": r.target_url,
                    "screenshot_filename": r.screenshot_info.get("filename"),
                    "overall_score": r.overall_score,
                    "classification": r.classification,
                    "validation_status": r.validation_status,
                    "total_issues": (
                        r.json_report.severity_levels.get("total", 0)
                        if r.json_report
                        else (len(r.validated_result.issues) if r.validated_result else 0)
                    ),
                    "critical_issues": (
                        r.json_report.severity_levels.get("critical", 0)
                        if r.json_report
                        else 0
                    ),
                }
                for r in records
            ],
        }


DEFAULT_EVALUATION_STORE = EvaluationStore()


def run_evaluation_job(
    *,
    evaluation_id: str,
    mode: EvaluationMode,
    store: EvaluationStore,
    screenshot_path: Path | None = None,
    target_url: str | None = None,
    reports_root: Path = DEFAULT_REPORTS_OUTPUT_ROOT,
    workflow_runner: Callable[..., dict[str, Any]] = run_usability_workflow,
    simulator_factory: Callable[[], InteractionSimulator] = InteractionSimulator,
) -> EvaluationRecord:
    """Execute evaluation pipeline, validation, and JSON/HTML reporting for a job."""
    run_dir = reports_root / evaluation_id
    run_dir.mkdir(parents=True, exist_ok=True)

    running_statuses = {agent: "Running" for agent in SEVEN_AGENT_KEYS}
    if mode in ("website_interaction", "complete_evaluation"):
        running_statuses["playwright_interaction"] = "Running"
    store.update(evaluation_id, status="running", agent_statuses=running_statuses)

    ocr_result = None
    annotated_b64: str | None = None
    screenshot_info: dict[str, Any] = {}
    interaction_res: InteractionSimulationResult | None = None
    active_image_path: Path | None = screenshot_path

    try:
        # If website_interaction mode without uploaded screenshot, capture initial page via Playwright.
        if active_image_path is None and target_url:
            sim = simulator_factory()
            interaction_res = sim.simulate(
                target_url, output_dir=run_dir / "interaction"
            )
            if interaction_res.screenshots_captured:
                candidate = Path(interaction_res.screenshots_captured[0])
                if candidate.exists():
                    active_image_path = candidate

        if active_image_path is not None and active_image_path.exists():
            meta = load_image_metadata(active_image_path)
            screenshot_info = meta.model_dump()
            try:
                _, ocr_result, _, _ = run_ocr_pipeline(
                    active_image_path, output_dir=run_dir / "ocr", strategy="auto"
                )
                ann_path = annotate_ocr_screenshot(
                    active_image_path, ocr_result, run_dir / "ocr" / "annotated.png"
                )
                annotated_b64 = (
                    "data:image/png;base64,"
                    + base64.b64encode(ann_path.read_bytes()).decode("ascii")
                )
            except (OCRServiceError, AnnotationServiceError, ImageServiceError, OSError) as exc:
                logger.warning("Non-fatal OCR/annotation warning in %s: %s", evaluation_id, exc)

        workflow_state: dict[str, Any] = {}
        workflow_error: str | None = None

        if active_image_path is not None:
            wf_mode = (
                "url_and_screenshot"
                if (mode in ("website_interaction", "complete_evaluation") and target_url)
                else "screenshot_only"
            )
            try:
                if interaction_res is not None and wf_mode == "url_and_screenshot":
                    # Avoid running Playwright twice if website_interaction already captured & simulated it.
                    workflow_state = dict(
                        workflow_runner(
                            active_image_path,
                            target_url=None,
                            mode="screenshot_only",
                            ocr_result=ocr_result,
                        )
                    )
                    workflow_state["interaction_result"] = interaction_res
                    statuses = dict(workflow_state.get("agent_statuses", {}))
                    statuses["playwright_interaction"] = (
                        "Failed" if interaction_res.status == "failed" else "Completed"
                    )
                    workflow_state["agent_statuses"] = statuses
                else:
                    workflow_state = dict(
                        workflow_runner(
                            active_image_path,
                            target_url=target_url if wf_mode == "url_and_screenshot" else None,
                            mode=wf_mode,
                            interaction_output_dir=run_dir / "interaction",
                            ocr_result=ocr_result,
                        )
                    )
                    interaction_res = workflow_state.get("interaction_result")
            except (UsabilityWorkflowError, Exception) as exc:
                workflow_error = str(exc)
                logger.error("Workflow execution error for %s: %s", evaluation_id, exc)
                workflow_state = {
                    "agent_statuses": {k: "Failed" for k in SEVEN_AGENT_KEYS},
                    "interaction_result": interaction_res,
                }
        else:
            workflow_error = (
                interaction_res.error_message
                if interaction_res and interaction_res.error_message
                else "No screenshot could be captured or loaded for agent analysis."
            )
            workflow_state = {
                "agent_statuses": {
                    **{k: "Failed" for k in SEVEN_AGENT_KEYS},
                    "playwright_interaction": "Failed",
                },
                "interaction_result": interaction_res,
            }

        validated = EvaluationValidator().validate(
            workflow_state, evaluation_id=evaluation_id
        )
        json_report = build_json_evaluation_report(
            evaluation_id=evaluation_id,
            validated=validated,
            workflow_state=workflow_state,
            screenshot_info=screenshot_info,
            target_url=target_url,
            mode=mode,
        )
        json_path = save_json_evaluation_report(json_report, output_dir=run_dir)
        html_path = save_html_evaluation_report(json_report, output_dir=run_dir)

        final_statuses = dict(workflow_state.get("agent_statuses", {}))
        for key in SEVEN_AGENT_KEYS:
            if key not in final_statuses:
                res_obj = validated.agent_results.get(key)
                final_statuses[key] = res_obj.status.title() if res_obj else "Missing"

        job_status: JobStatus
        if validated.validation_status == "valid":
            job_status = "completed"
        elif validated.validation_status == "partial":
            job_status = "partial"
        else:
            job_status = "failed"

        updated = store.update(
            evaluation_id,
            status=job_status,
            screenshot_info=screenshot_info,
            agent_statuses=final_statuses,
            overall_score=validated.overall_score,
            classification=json_report.classification,
            validation_status=validated.validation_status,
            validated_result=validated,
            json_report=json_report,
            json_report_path=str(json_path),
            html_report_path=str(html_path),
            ocr_result=ocr_result.model_dump() if ocr_result else None,
            annotated_image_base64=annotated_b64,
            interaction_result=interaction_res,
            error_message=workflow_error,
        )
        assert updated is not None
        return updated

    except (InteractionSimulatorError, ImageServiceError, Exception) as exc:
        logger.exception("Fatal error in evaluation job %s: %s", evaluation_id, exc)
        failed_statuses = {k: "Failed" for k in SEVEN_AGENT_KEYS}
        if mode in ("website_interaction", "complete_evaluation"):
            failed_statuses["playwright_interaction"] = "Failed"
        updated = store.update(
            evaluation_id,
            status="failed",
            agent_statuses=failed_statuses,
            error_message=str(exc),
        )
        assert updated is not None
        return updated
