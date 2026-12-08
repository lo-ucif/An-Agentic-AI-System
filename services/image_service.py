"""Image loading, validation, metadata extraction, and Vision encoding service."""

from __future__ import annotations

import base64
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from schemas.image import ImageMetadata, ImageProcessingResult

SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
SUPPORTED_SCREENSHOT_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}

_FORMAT_TO_MIME = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "WEBP": "image/webp",
    "GIF": "image/gif",
}

_MODE_CHANNELS = {
    "1": 1,
    "L": 1,
    "P": 1,
    "LA": 2,
    "RGB": 3,
    "YCbCr": 3,
    "LAB": 3,
    "HSV": 3,
    "RGBA": 4,
    "CMYK": 4,
}


class ImageServiceError(Exception):
    """Raised when a screenshot image cannot be loaded or validated."""


def find_example_screenshots(examples_dir: Path) -> list[Path]:
    """Return sorted supported image files found in the examples directory."""
    if not examples_dir.exists():
        return []
    return sorted(
        path
        for path in examples_dir.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS
    )


def validate_image_file(
    image_path: str | Path,
    *,
    allowed_extensions: set[str] | None = None,
) -> Path:
    """Validate that an image file exists, is non-empty, and has a supported extension."""
    path = Path(image_path)
    extensions = (
        allowed_extensions
        if allowed_extensions is not None
        else SUPPORTED_SCREENSHOT_EXTENSIONS
    )

    if not path.exists() or not path.is_file():
        raise ImageServiceError(f"Screenshot file not found: {path}")

    if path.suffix.lower() not in extensions:
        raise ImageServiceError(
            f"Unsupported image format '{path.suffix}'. "
            f"Supported formats: {', '.join(sorted(extensions))}"
        )

    if path.stat().st_size == 0:
        raise ImageServiceError(f"Screenshot file is empty (0 bytes): {path}")

    return path


def _decode_with_opencv(path: Path) -> np.ndarray:
    """Decode an image file into a NumPy array using OpenCV safely on Windows paths."""
    raw_bytes = np.fromfile(str(path), dtype=np.uint8)
    if raw_bytes.size == 0:
        raise ImageServiceError(f"Screenshot file contains no readable bytes: {path}")
    decoded = cv2.imdecode(raw_bytes, cv2.IMREAD_UNCHANGED)
    if decoded is None or decoded.size == 0:
        raise ImageServiceError(
            f"Corrupted or unreadable image data in '{path}'."
        )
    return decoded


def load_image_metadata(image_path: str | Path) -> ImageMetadata:
    """Validate an image file and extract its dimensions, format, channels, and size."""
    path = validate_image_file(image_path, allowed_extensions=SUPPORTED_SCREENSHOT_EXTENSIONS)

    try:
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            width, height = img.size
            image_format = (img.format or "").upper()
            pil_mode = img.mode
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageServiceError(f"Invalid or corrupted image file '{path}': {exc}") from exc

    if image_format not in {"PNG", "JPEG", "WEBP"}:
        raise ImageServiceError(
            f"Unsupported decoded image format '{image_format}' for file: {path}"
        )

    if width <= 0 or height <= 0:
        raise ImageServiceError(f"Invalid image dimensions ({width}x{height}) in: {path}")

    cv_image = _decode_with_opencv(path)
    if cv_image.ndim == 2:
        channels = 1
    elif cv_image.ndim == 3:
        channels = int(cv_image.shape[2])
    else:
        channels = _MODE_CHANNELS.get(pil_mode, 3)

    return ImageMetadata(
        filename=path.name,
        format=image_format,
        width=width,
        height=height,
        channels=channels,
        file_size=path.stat().st_size,
    )


def inspect_screenshot(image_path: str | Path) -> ImageProcessingResult:
    """Inspect a screenshot and return a pending ImageProcessingResult with metadata."""
    metadata = load_image_metadata(image_path)
    return ImageProcessingResult(
        original_image_path=str(Path(image_path).resolve()),
        width=metadata.width,
        height=metadata.height,
        image_format=metadata.format,
        channels=metadata.channels,
        processed_image_path=None,
        processing_status="pending",
        metadata=metadata,
    )


def load_image_as_data_url(image_path: str | Path) -> tuple[str, dict[str, int | str]]:
    """Validate an image file and encode it as a base64 data URL.

    Returns a tuple of (data_url, metadata).
    """
    path = validate_image_file(image_path, allowed_extensions=SUPPORTED_IMAGE_EXTENSIONS)

    try:
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            width, height = img.size
            image_format = (img.format or "").upper()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageServiceError(f"Invalid or unreadable image file '{path}': {exc}") from exc

    mime_type = _FORMAT_TO_MIME.get(image_format)
    if mime_type is None:
        raise ImageServiceError(
            f"Unsupported decoded image format '{image_format}' for file: {path}"
        )

    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    data_url = f"data:{mime_type};base64,{encoded}"
    metadata: dict[str, int | str] = {
        "path": str(path),
        "format": image_format,
        "mime_type": mime_type,
        "width": width,
        "height": height,
    }
    return data_url, metadata
