"""FastAPI HTTP API server entry point for the Usability AI Agent backend."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import uuid4

import uvicorn
from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from config.ocr_settings import OCRConfigurationError, get_ocr_settings
from config.settings import ConfigurationError, load_settings
from evaluation.comparison import EvaluationComparison, load_evaluation_dataset
from reports.evaluation_report import DEFAULT_REPORTS_OUTPUT_ROOT
from reports.research_report import (
    TestingSummarySnapshot,
    build_final_research_report,
    save_research_reports,
)
from services.analysis_pipeline import DEFAULT_UPLOADS_ROOT, run_screenshot_analysis
from services.evaluation_store import (
    DEFAULT_EVALUATION_STORE,
    EvaluationMode,
    run_evaluation_job,
)
from services.image_service import SUPPORTED_SCREENSHOT_EXTENSIONS, ImageServiceError

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
DATASET_MANIFEST_PATH = (
    Path(__file__).resolve().parent / "data" / "evaluation_dataset" / "dataset_manifest.json"
)
TESTING_REPORT_PATH = (
    Path(__file__).resolve().parent / "reports" / "testing_report.json"
)


def _check_runtime_capabilities() -> dict[str, bool]:
    ocr_ready = True
    try:
        get_ocr_settings()
    except OCRConfigurationError:
        ocr_ready = False

    llm_ready = True
    try:
        load_settings()
    except ConfigurationError:
        llm_ready = False

    return {
        "ocr_ready": ocr_ready,
        "llm_ready": llm_ready,
    }


app = FastAPI(
    title="AI Usability Evaluation System API",
    version="1.0.0",
    description="FastAPI REST backend for multi-agent GUI usability evaluation, Playwright simulation, validation, and JSON/HTML reporting.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "*",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/")
@app.get("/health")
async def root_health() -> JSONResponse:
    """Health check endpoint used by the frontend connection probe."""
    return JSONResponse(
        {
            "status": "ok",
            "service": "usability-ai-agent",
            "analyze_endpoint": "/api/analyze",
            "evaluations_endpoint": "/api/v1/evaluations",
            **_check_runtime_capabilities(),
        }
    )


@app.post("/api/analyze")
async def analyze_upload(request: Request) -> JSONResponse:
    """Legacy synchronous screenshot upload route preserved for backward compatibility."""
    content_type = request.headers.get("content-type", "")
    if "multipart/form-data" not in content_type.lower():
        return JSONResponse(
            {"detail": "Expected multipart/form-data upload with a 'file' field."},
            status_code=400,
        )

    try:
        form = await request.form()
    except Exception as exc:
        return JSONResponse(
            {"detail": f"Invalid multipart upload payload: {exc}"},
            status_code=400,
        )

    upload = form.get("file")
    if upload is None or not hasattr(upload, "read"):
        return JSONResponse(
            {"detail": "Missing required form field 'file'."},
            status_code=400,
        )

    raw_filename = Path(getattr(upload, "filename", None) or "screenshot.png").name
    suffix = Path(raw_filename).suffix.lower()
    if suffix not in SUPPORTED_SCREENSHOT_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_SCREENSHOT_EXTENSIONS))
        return JSONResponse(
            {
                "detail": (
                    f"Unsupported image format '{suffix or 'unknown'}'. "
                    f"Supported formats: {allowed}"
                )
            },
            status_code=400,
        )

    payload_bytes = await upload.read()
    if not payload_bytes:
        return JSONResponse(
            {"detail": "Uploaded screenshot file is empty (0 bytes)."},
            status_code=400,
        )
    if len(payload_bytes) > MAX_UPLOAD_BYTES:
        return JSONResponse(
            {"detail": "Uploaded file exceeds the 25 MB limit."},
            status_code=413,
        )

    analysis_id = f"run-{uuid4().hex[:12]}"
    run_dir = DEFAULT_UPLOADS_ROOT / analysis_id
    run_dir.mkdir(parents=True, exist_ok=True)
    saved_path = run_dir / raw_filename
    saved_path.write_bytes(payload_bytes)

    try:
        result = run_screenshot_analysis(
            saved_path,
            analysis_id=analysis_id,
            output_dir=run_dir,
        )
    except ImageServiceError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse(
            {"detail": f"Backend analysis failed: {exc}"},
            status_code=500,
        )

    return JSONResponse(result, status_code=200)


@app.post("/api/v1/evaluations", status_code=202)
async def create_evaluation(
    background_tasks: BackgroundTasks,
    mode: EvaluationMode = Form("screenshot_analysis"),
    target_url: str | None = Form(None),
    file: UploadFile | None = File(None),
) -> JSONResponse:
    """Create and execute a multi-agent usability evaluation job."""
    cleaned_url = target_url.strip() if target_url and target_url.strip() else None

    if mode == "screenshot_analysis" and file is None:
        raise HTTPException(
            status_code=400,
            detail="Screenshot file is required for 'screenshot_analysis' mode.",
        )
    if mode == "website_interaction" and not cleaned_url:
        raise HTTPException(
            status_code=400,
            detail="target_url is required for 'website_interaction' mode.",
        )
    if mode == "complete_evaluation" and (file is None or not cleaned_url):
        raise HTTPException(
            status_code=400,
            detail="Both screenshot file and target_url are required for 'complete_evaluation' mode.",
        )

    eval_id = f"eval-{uuid4().hex[:12]}"
    run_dir = DEFAULT_REPORTS_OUTPUT_ROOT / eval_id
    run_dir.mkdir(parents=True, exist_ok=True)

    saved_path: Path | None = None
    screenshot_info: dict[str, Any] = {}

    if file is not None:
        raw_filename = Path(file.filename or "screenshot.png").name
        suffix = Path(raw_filename).suffix.lower()
        if suffix not in SUPPORTED_SCREENSHOT_EXTENSIONS:
            allowed = ", ".join(sorted(SUPPORTED_SCREENSHOT_EXTENSIONS))
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported image format '{suffix or 'unknown'}'. Supported formats: {allowed}",
            )
        payload_bytes = await file.read()
        if not payload_bytes:
            raise HTTPException(
                status_code=400,
                detail="Uploaded screenshot file is empty (0 bytes).",
            )
        if len(payload_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Uploaded file exceeds the 25 MB limit.",
            )
        saved_path = run_dir / raw_filename
        saved_path.write_bytes(payload_bytes)
        screenshot_info = {"filename": raw_filename, "file_size": len(payload_bytes)}

    record = DEFAULT_EVALUATION_STORE.create_record(
        evaluation_id=eval_id,
        mode=mode,
        target_url=cleaned_url,
        screenshot_info=screenshot_info,
    )

    background_tasks.add_task(
        run_evaluation_job,
        evaluation_id=eval_id,
        mode=mode,
        store=DEFAULT_EVALUATION_STORE,
        screenshot_path=saved_path,
        target_url=cleaned_url,
    )

    return JSONResponse(record.model_dump(), status_code=202)


@app.get("/api/v1/evaluations")
async def list_evaluations() -> JSONResponse:
    """List all evaluations along with dashboard KPI summaries."""
    return JSONResponse(DEFAULT_EVALUATION_STORE.dashboard_summary(), status_code=200)


@app.get("/api/v1/evaluations/{evaluation_id}")
async def get_evaluation(evaluation_id: str) -> JSONResponse:
    """Return full evaluation details, validation output, and structured report."""
    record = DEFAULT_EVALUATION_STORE.get(evaluation_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Evaluation '{evaluation_id}' not found.")
    return JSONResponse(record.model_dump(), status_code=200)


@app.get("/api/v1/evaluations/{evaluation_id}/status")
async def get_evaluation_status(evaluation_id: str) -> JSONResponse:
    """Return execution status of the evaluation job and all 7 agents."""
    record = DEFAULT_EVALUATION_STORE.get(evaluation_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Evaluation '{evaluation_id}' not found.")
    return JSONResponse(
        {
            "evaluation_id": record.evaluation_id,
            "mode": record.mode,
            "status": record.status,
            "updated_at": record.updated_at,
            "agent_statuses": record.agent_statuses,
            "validation_status": record.validation_status,
            "overall_score": record.overall_score,
            "error_message": record.error_message,
        },
        status_code=200,
    )


@app.get("/api/v1/evaluations/{evaluation_id}/report/json")
async def download_evaluation_json_report(evaluation_id: str) -> FileResponse:
    """Download the generated Pydantic-validated JSON report for an evaluation."""
    record = DEFAULT_EVALUATION_STORE.get(evaluation_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Evaluation '{evaluation_id}' not found.")
    if not record.json_report_path or not Path(record.json_report_path).exists():
        raise HTTPException(
            status_code=404,
            detail=f"JSON report is not available yet for evaluation '{evaluation_id}'.",
        )
    return FileResponse(
        path=record.json_report_path,
        media_type="application/json",
        filename=f"{evaluation_id}_report.json",
    )


@app.get("/api/v1/evaluations/{evaluation_id}/report/html")
async def download_evaluation_html_report(evaluation_id: str) -> HTMLResponse:
    """Serve the standalone HTML report so it opens directly in the browser or downloads."""
    record = DEFAULT_EVALUATION_STORE.get(evaluation_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Evaluation '{evaluation_id}' not found.")
    if not record.html_report_path or not Path(record.html_report_path).exists():
        raise HTTPException(
            status_code=404,
            detail=f"HTML report is not available yet for evaluation '{evaluation_id}'.",
        )
    html_text = Path(record.html_report_path).read_text(encoding="utf-8")
    return HTMLResponse(content=html_text, status_code=200)


def _compute_current_research_report() -> tuple[Any, Path, Path]:
    samples = load_evaluation_dataset(DATASET_MANIFEST_PATH)
    comparison = EvaluationComparison().compare(samples)

    testing_snap = TestingSummarySnapshot()
    if TESTING_REPORT_PATH.exists():
        import json

        raw_test = json.loads(TESTING_REPORT_PATH.read_text(encoding="utf-8"))
        testing_snap = TestingSummarySnapshot(
            total_tests=int(raw_test.get("total_tests", 0)),
            passed_tests=int(raw_test.get("passed_tests", 0)),
            failed_tests=int(raw_test.get("failed_tests", 0)),
            skipped_tests=int(raw_test.get("skipped_tests", 0)),
            coverage_percent=raw_test.get("coverage_percent"),
            execution_time_seconds=raw_test.get("execution_time_seconds"),
            known_limitations=list(raw_test.get("known_limitations", [])),
        )

    research_report = build_final_research_report(comparison, testing_snap)
    json_path, html_path = save_research_reports(research_report)
    return research_report, json_path, html_path


@app.get("/api/v1/research/comparison")
async def get_research_comparison() -> JSONResponse:
    """Return real Phase 14 AI vs Human Expert comparison metrics."""
    samples = load_evaluation_dataset(DATASET_MANIFEST_PATH)
    comparison = EvaluationComparison().compare(samples)
    return JSONResponse(comparison.model_dump(), status_code=200)


@app.get("/api/v1/research/report/json")
async def get_research_report_json() -> FileResponse:
    """Generate and serve the Phase 14 research report JSON."""
    _, json_path, _ = _compute_current_research_report()
    return FileResponse(
        path=str(json_path),
        media_type="application/json",
        filename="research_report.json",
    )


@app.get("/api/v1/research/report/html")
async def get_research_report_html() -> HTMLResponse:
    """Generate and serve the Phase 14 standalone HTML research report."""
    _, _, html_path = _compute_current_research_report()
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"), status_code=200)


def main() -> None:
    """Start the FastAPI HTTP server on http://127.0.0.1:8000."""
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
