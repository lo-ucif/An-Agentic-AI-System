"""Phase 03 Step 1 & Step 4 tests for services/image_service.py and schemas/image.py."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from schemas.image import ImageMetadata, ImageProcessingResult
from services.image_service import (
    ImageServiceError,
    inspect_screenshot,
    load_image_metadata,
)


@pytest.mark.parametrize(
    ("ext", "pil_mode", "expected_format", "expected_channels"),
    [
        (".png", "RGB", "PNG", 3),
        (".png", "RGBA", "PNG", 4),
        (".png", "L", "PNG", 1),
        (".jpg", "RGB", "JPEG", 3),
        (".jpeg", "RGB", "JPEG", 3),
        (".webp", "RGB", "WEBP", 3),
    ],
)
def test_load_valid_screenshot_and_extract_metadata(
    tmp_path: Path,
    ext: str,
    pil_mode: str,
    expected_format: str,
    expected_channels: int,
) -> None:
    """Valid PNG/JPG/JPEG/WEBP screenshots should yield accurate dimensions and channels."""
    img = Image.new(pil_mode, (320, 180), color=128 if pil_mode == "L" else (10, 20, 30))
    img_path = tmp_path / f"screen{ext}"
    img.save(img_path)

    metadata = load_image_metadata(img_path)
    assert isinstance(metadata, ImageMetadata)
    assert metadata.filename == f"screen{ext}"
    assert metadata.format == expected_format
    assert metadata.width == 320
    assert metadata.height == 180
    assert metadata.channels == expected_channels
    assert metadata.file_size > 0


def test_inspect_screenshot_returns_pending_processing_result(tmp_path: Path) -> None:
    """inspect_screenshot should return ImageProcessingResult separating original & processed paths."""
    img = Image.new("RGB", (640, 480), color=(240, 240, 240))
    img_path = tmp_path / "registration.png"
    img.save(img_path)

    result = inspect_screenshot(img_path)
    assert isinstance(result, ImageProcessingResult)
    assert result.original_image_path == str(img_path.resolve())
    assert result.processed_image_path is None
    assert result.processing_status == "pending"
    assert result.width == 640
    assert result.height == 480
    assert result.image_format == "PNG"
    assert result.channels == 3


def test_reject_missing_image(tmp_path: Path) -> None:
    """Missing screenshot files must raise ImageServiceError."""
    with pytest.raises(ImageServiceError, match="not found"):
        load_image_metadata(tmp_path / "missing.png")


def test_reject_empty_zero_byte_image(tmp_path: Path) -> None:
    """Zero-byte image files must be rejected."""
    empty_path = tmp_path / "empty.png"
    empty_path.write_bytes(b"")

    with pytest.raises(ImageServiceError, match="empty"):
        load_image_metadata(empty_path)


def test_reject_corrupted_image(tmp_path: Path) -> None:
    """Corrupted non-image bytes with a valid extension must be rejected."""
    corrupt_path = tmp_path / "corrupt.png"
    corrupt_path.write_bytes(b"not actually a valid png payload")

    with pytest.raises(ImageServiceError, match="Invalid or corrupted"):
        load_image_metadata(corrupt_path)


def test_reject_unsupported_extension(tmp_path: Path) -> None:
    """Unsupported extensions like .bmp must be rejected."""
    bmp_path = tmp_path / "screen.bmp"
    Image.new("RGB", (50, 50), color="white").save(bmp_path, format="BMP")

    with pytest.raises(ImageServiceError, match="Unsupported image format"):
        load_image_metadata(bmp_path)
