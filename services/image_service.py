"""Image loading and encoding utilities for Vision LLM analysis.

Note: OCR processing is intentionally deferred to a later phase.
"""

from __future__ import annotations

import base64
from pathlib import Path

from PIL import Image, UnidentifiedImageError

SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

_FORMAT_TO_MIME = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "WEBP": "image/webp",
    "GIF": "image/gif",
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


def load_image_as_data_url(image_path: str | Path) -> tuple[str, dict[str, int | str]]:
    """Validate an image file and encode it as a base64 data URL.

    Returns a tuple of (data_url, metadata).
    """
    path = Path(image_path)
    if not path.exists() or not path.is_file():
        raise ImageServiceError(f"Screenshot file not found: {path}")

    if path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        raise ImageServiceError(
            f"Unsupported image format '{path.suffix}'. "
            f"Supported formats: {', '.join(sorted(SUPPORTED_IMAGE_EXTENSIONS))}"
        )

    try:
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            width, height = img.size
            image_format = (img.format or "").upper()
    except (UnidentifiedImageError, OSError) as exc:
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
