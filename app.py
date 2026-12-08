"""HTTP API server entry point for the Usability AI Agent backend."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import uvicorn
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from config.ocr_settings import OCRConfigurationError, get_ocr_settings
from config.settings import ConfigurationError, load_settings
from services.analysis_pipeline import DEFAULT_UPLOADS_ROOT, run_screenshot_analysis
from services.image_service import SUPPORTED_SCREENSHOT_EXTENSIONS, ImageServiceError

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB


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


async def root_health(_request: Request) -> JSONResponse:
    """Health check endpoint used by the frontend connection probe."""
    return JSONResponse(
        {
            "status": "ok",
            "service": "usability-ai-agent",
            "analyze_endpoint": "/api/analyze",
            **_check_runtime_capabilities(),
        }
    )


async def analyze_upload(request: Request) -> JSONResponse:
    """Accept a multipart screenshot upload and run the usability analysis pipeline."""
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


app = Starlette(
    debug=False,
    routes=[
        Route("/", endpoint=root_health, methods=["GET"]),
        Route("/health", endpoint=root_health, methods=["GET"]),
        Route("/api/analyze", endpoint=analyze_upload, methods=["POST"]),
    ],
    middleware=[
        Middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["*"],
        )
    ],
)


def main() -> None:
    """Start the local HTTP API server on http://127.0.0.1:8000."""
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
