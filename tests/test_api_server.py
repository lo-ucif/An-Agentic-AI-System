"""Tests for the HTTP API server endpoints in app.py."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from starlette.testclient import TestClient

from app import app


@pytest.fixture
def client() -> TestClient:
    """Return a Starlette TestClient bound to the ASGI app."""
    return TestClient(app)


def test_root_health_returns_ok(client: TestClient) -> None:
    """GET / should return 200 OK with service metadata for frontend health probes."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["analyze_endpoint"] == "/api/analyze"


def test_analyze_rejects_unsupported_extension(client: TestClient) -> None:
    """POST /api/analyze should reject non-image file extensions with HTTP 400."""
    response = client.post(
        "/api/analyze",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400
    assert "Unsupported image format" in response.json()["detail"]


def test_analyze_rejects_empty_file(client: TestClient) -> None:
    """POST /api/analyze should reject empty image uploads with HTTP 400."""
    response = client.post(
        "/api/analyze",
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_analyze_rejects_missing_file_field(client: TestClient) -> None:
    """POST /api/analyze should return HTTP 400 when 'file' field is absent."""
    response = client.post("/api/analyze", data={"other": "value"})
    assert response.status_code == 400
    assert "file" in response.json()["detail"].lower()


def test_analyze_valid_screenshot_pipeline(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /api/analyze should process a valid PNG and return metadata, OCR, and annotated image."""
    import app as app_module
    import services.analysis_pipeline as pipeline_module

    uploads_root = tmp_path / "uploads"
    monkeypatch.setattr(app_module, "DEFAULT_UPLOADS_ROOT", uploads_root)
    monkeypatch.setattr(pipeline_module, "DEFAULT_UPLOADS_ROOT", uploads_root)
    # Force offline mode (no live LLM calls during unit tests)
    monkeypatch.setenv("OPENAI_API_KEY", "your_api_key_here")
    monkeypatch.setenv("OPENAI_MODEL", "your_vision_model_here")

    img_path = tmp_path / "sample_ui.png"
    img = Image.new("RGB", (320, 140), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((24, 48), "LOGIN", fill=(15, 23, 42))
    img.save(img_path, format="PNG")

    response = client.post(
        "/api/analyze",
        files={"file": ("sample_ui.png", img_path.read_bytes(), "image/png")},
    )
    assert response.status_code == 200
    payload = response.json()

    assert payload["image_metadata"]["filename"] == "sample_ui.png"
    assert payload["image_metadata"]["width"] == 320
    assert payload["image_metadata"]["height"] == 140
    assert payload["stages"]["image_loading"]["status"] == "Completed"
    assert payload["stages"]["color_analysis"]["status"] == "Completed"
    assert payload["ocr"] is not None
    assert payload["annotated_image_base64"].startswith("data:image/png;base64,")
    assert payload["stages"]["accessibility_analysis"]["status"] == "Pending"
