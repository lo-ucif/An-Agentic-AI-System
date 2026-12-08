"""Offline unit tests for image_service and LLMService initialization."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image
from pydantic import SecretStr

from config.settings import Settings
from services.image_service import (
    ImageServiceError,
    find_example_screenshots,
    load_image_as_data_url,
)
from services.llm_service import LLMService


def test_find_example_screenshots_filters_supported_formats(tmp_path: Path) -> None:
    """Only supported image files should be returned from the examples directory."""
    (tmp_path / "notes.txt").write_text("not an image", encoding="utf-8")
    (tmp_path / ".gitkeep").write_text("", encoding="utf-8")
    img = Image.new("RGB", (10, 10), color="white")
    img_path = tmp_path / "sample.png"
    img.save(img_path)

    found = find_example_screenshots(tmp_path)
    assert found == [img_path]


def test_load_image_as_data_url_valid_png(tmp_path: Path) -> None:
    """Valid PNG files should encode to a base64 image/png data URL with metadata."""
    img = Image.new("RGB", (64, 32), color="blue")
    img_path = tmp_path / "ui.png"
    img.save(img_path)

    data_url, metadata = load_image_as_data_url(img_path)
    assert data_url.startswith("data:image/png;base64,")
    assert metadata["width"] == 64
    assert metadata["height"] == 32
    assert metadata["format"] == "PNG"


def test_load_image_as_data_url_missing_file_raises(tmp_path: Path) -> None:
    """Missing files should raise ImageServiceError."""
    with pytest.raises(ImageServiceError, match="not found"):
        load_image_as_data_url(tmp_path / "does_not_exist.png")


def test_load_image_as_data_url_unsupported_extension_raises(tmp_path: Path) -> None:
    """Unsupported file extensions should raise ImageServiceError."""
    bad_file = tmp_path / "screen.bmp"
    bad_file.write_bytes(b"BM")
    with pytest.raises(ImageServiceError, match="Unsupported image format"):
        load_image_as_data_url(bad_file)


def test_llm_service_reuses_single_client_instance() -> None:
    """LLMService.get_client() should initialize and reuse one ChatOpenAI client."""
    settings = Settings(
        openai_api_key=SecretStr("sk-test-key-123"),
        openai_model="gpt-4o-mini",
        openai_temperature=0.0,
    )
    service = LLMService(settings=settings)
    client_first = service.get_client()
    client_second = service.get_client()
    assert client_first is client_second
    assert service.model_name == "gpt-4o-mini"
