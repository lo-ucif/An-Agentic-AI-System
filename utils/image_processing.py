"""OpenCV and Pillow image preprocessing utilities for GUI analysis and OCR.

All functions preserve the input image without in-place mutation and save
processed outputs separately from the original screenshot.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import cv2
import numpy as np
from PIL import Image

from services.image_service import SUPPORTED_SCREENSHOT_EXTENSIONS, validate_image_file

OCRPreprocessingStrategy = Literal[
    "original",
    "grayscale",
    "upscale_grayscale",
    "otsu",
    "adaptive",
    "denoise_adaptive",
]


class ImageProcessingError(ValueError):
    """Raised when an image array or preprocessing argument is invalid."""


def _validate_image_array(image: np.ndarray) -> None:
    """Ensure the provided NumPy image array is non-empty and 2D or 3D."""
    if not isinstance(image, np.ndarray) or image.size == 0:
        raise ImageProcessingError("Image array is empty or invalid.")
    if image.ndim not in (2, 3):
        raise ImageProcessingError(
            f"Expected a 2D or 3D image array, got {image.ndim}D."
        )
    if image.shape[0] <= 0 or image.shape[1] <= 0:
        raise ImageProcessingError(f"Invalid image dimensions: {image.shape[:2]}.")


def load_image(image_path: str | Path) -> np.ndarray:
    """Load a screenshot from disk into an OpenCV NumPy array without modifying the file."""
    path = validate_image_file(image_path, allowed_extensions=SUPPORTED_SCREENSHOT_EXTENSIONS)
    raw_bytes = np.fromfile(str(path), dtype=np.uint8)
    if raw_bytes.size == 0:
        raise ImageProcessingError(f"Image file is empty: {path}")

    image = cv2.imdecode(raw_bytes, cv2.IMREAD_UNCHANGED)
    if image is None or image.size == 0:
        raise ImageProcessingError(f"Failed to decode image file: {path}")
    return image


def to_grayscale(image: np.ndarray) -> np.ndarray:
    """Convert an OpenCV BGR, BGRA, or grayscale image into a 2D grayscale copy."""
    _validate_image_array(image)
    if image.ndim == 2:
        return image.copy()

    channels = image.shape[2]
    if channels == 1:
        return image[:, :, 0].copy()
    if channels == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if channels == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)

    raise ImageProcessingError(f"Unsupported channel count for grayscale conversion: {channels}")


def resize_image(
    image: np.ndarray,
    *,
    width: int | None = None,
    height: int | None = None,
    scale: float | None = None,
    max_width: int | None = None,
    max_height: int | None = None,
) -> tuple[np.ndarray, float]:
    """Resize an image while preserving aspect ratio and avoiding unnecessary scaling.

    Returns a tuple of ``(resized_image_copy, scale_factor)``.
    """
    _validate_image_array(image)
    orig_height, orig_width = image.shape[:2]

    provided_modes = sum(
        opt is not None for opt in (width, height, scale)
    ) + (1 if (max_width is not None or max_height is not None) else 0)
    if provided_modes != 1:
        raise ImageProcessingError(
            "Provide exactly one sizing mode: width, height, scale, or max_width/max_height."
        )

    computed_scale = 1.0
    if scale is not None:
        if scale <= 0:
            raise ImageProcessingError(f"Scale factor must be positive, got {scale}.")
        computed_scale = float(scale)
    elif width is not None:
        if width <= 0:
            raise ImageProcessingError(f"Target width must be positive, got {width}.")
        computed_scale = width / orig_width
    elif height is not None:
        if height <= 0:
            raise ImageProcessingError(f"Target height must be positive, got {height}.")
        computed_scale = height / orig_height
    else:
        ratios: list[float] = []
        if max_width is not None:
            if max_width <= 0:
                raise ImageProcessingError(f"max_width must be positive, got {max_width}.")
            if orig_width > max_width:
                ratios.append(max_width / orig_width)
        if max_height is not None:
            if max_height <= 0:
                raise ImageProcessingError(f"max_height must be positive, got {max_height}.")
            if orig_height > max_height:
                ratios.append(max_height / orig_height)
        computed_scale = min(ratios) if ratios else 1.0

    if abs(computed_scale - 1.0) < 1e-6:
        return image.copy(), 1.0

    new_width = max(1, int(round(orig_width * computed_scale)))
    new_height = max(1, int(round(orig_height * computed_scale)))
    if new_width == orig_width and new_height == orig_height:
        return image.copy(), 1.0

    interpolation = cv2.INTER_AREA if computed_scale < 1.0 else cv2.INTER_CUBIC
    resized = cv2.resize(image, (new_width, new_height), interpolation=interpolation)
    actual_scale = new_width / orig_width
    return resized, actual_scale


def crop_image(
    image: np.ndarray,
    x: int,
    y: int,
    width: int,
    height: int,
) -> np.ndarray:
    """Crop a rectangular region from an image using ``(x, y, width, height)`` coordinates."""
    _validate_image_array(image)
    img_height, img_width = image.shape[:2]

    if width <= 0 or height <= 0:
        raise ImageProcessingError(
            f"Crop width and height must be positive, got ({width}, {height})."
        )
    if x < 0 or y < 0 or x + width > img_width or y + height > img_height:
        raise ImageProcessingError(
            f"Crop region (x={x}, y={y}, width={width}, height={height}) "
            f"exceeds image bounds ({img_width}x{img_height})."
        )

    return image[y : y + height, x : x + width].copy()


def cv2_to_pillow(image: np.ndarray) -> Image.Image:
    """Convert an OpenCV BGR/BGRA/grayscale array to a Pillow Image."""
    _validate_image_array(image)
    if image.ndim == 2:
        return Image.fromarray(image, mode="L")

    channels = image.shape[2]
    if channels == 1:
        return Image.fromarray(image[:, :, 0], mode="L")
    if channels == 3:
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb, mode="RGB")
    if channels == 4:
        rgba = cv2.cvtColor(image, cv2.COLOR_BGRA2RGBA)
        return Image.fromarray(rgba, mode="RGBA")

    raise ImageProcessingError(f"Unsupported channel count for Pillow conversion: {channels}")


def pillow_to_cv2(pil_image: Image.Image) -> np.ndarray:
    """Convert a Pillow Image into an OpenCV BGR/BGRA/grayscale NumPy array."""
    if pil_image is None or pil_image.width <= 0 or pil_image.height <= 0:
        raise ImageProcessingError("Pillow image is empty or invalid.")

    mode = pil_image.mode
    if mode == "L":
        return np.array(pil_image, dtype=np.uint8)
    if mode == "RGB":
        return cv2.cvtColor(np.array(pil_image, dtype=np.uint8), cv2.COLOR_RGB2BGR)
    if mode == "RGBA":
        return cv2.cvtColor(np.array(pil_image, dtype=np.uint8), cv2.COLOR_RGBA2BGRA)

    rgb_image = pil_image.convert("RGB")
    return cv2.cvtColor(np.array(rgb_image, dtype=np.uint8), cv2.COLOR_RGB2BGR)


def apply_noise_reduction(image: np.ndarray, kernel_size: int = 3) -> np.ndarray:
    """Apply gentle median blur to reduce salt-and-pepper noise without blurring edges."""
    _validate_image_array(image)
    if kernel_size < 3 or kernel_size % 2 == 0:
        raise ImageProcessingError(
            f"Median blur kernel_size must be an odd integer >= 3, got {kernel_size}."
        )
    return cv2.medianBlur(image, kernel_size)


def apply_thresholding(
    image: np.ndarray,
    *,
    mode: Literal["otsu", "adaptive"] = "otsu",
    block_size: int = 15,
    c: int = 8,
) -> np.ndarray:
    """Binarize a grayscale image using Otsu's global threshold or adaptive thresholding."""
    gray = to_grayscale(image)
    if mode == "otsu":
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return binary
    if mode == "adaptive":
        if block_size < 3 or block_size % 2 == 0:
            raise ImageProcessingError(
                f"Adaptive threshold block_size must be an odd integer >= 3, got {block_size}."
            )
        return cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            block_size,
            c,
        )
    raise ImageProcessingError(f"Unsupported thresholding mode: {mode}")


def prepare_image_for_ocr(
    image: np.ndarray,
    *,
    strategy: OCRPreprocessingStrategy = "grayscale",
    scale_factor: float | None = None,
    min_height_for_upscale: int = 800,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Prepare a screenshot copy for Tesseract OCR using a selectable strategy.

    Avoids applying unnecessary transforms blindly and reports exact scale ratios so
    OCR bounding boxes can be mapped back to original screenshot coordinates.
    """
    _validate_image_array(image)
    orig_height, orig_width = image.shape[:2]
    operations: list[str] = []
    working = image.copy()
    applied_scale_x = 1.0
    applied_scale_y = 1.0

    if strategy == "original":
        operations.append("copy_original")
    elif strategy == "grayscale":
        working = to_grayscale(working)
        operations.append("grayscale")
    elif strategy == "upscale_grayscale":
        working = to_grayscale(working)
        operations.append("grayscale")
        target_scale = scale_factor
        if target_scale is None and orig_height < min_height_for_upscale:
            target_scale = 2.0
        if target_scale is not None and abs(target_scale - 1.0) > 1e-6:
            working, _ = resize_image(working, scale=target_scale)
            proc_h, proc_w = working.shape[:2]
            applied_scale_x = proc_w / orig_width
            applied_scale_y = proc_h / orig_height
            operations.append(f"resize({applied_scale_x:.2f}x)")
    elif strategy == "otsu":
        working = to_grayscale(working)
        operations.append("grayscale")
        working = apply_thresholding(working, mode="otsu")
        operations.append("otsu_threshold")
    elif strategy == "adaptive":
        working = to_grayscale(working)
        operations.append("grayscale")
        working = apply_thresholding(working, mode="adaptive")
        operations.append("adaptive_threshold")
    elif strategy == "denoise_adaptive":
        working = to_grayscale(working)
        operations.append("grayscale")
        working = apply_noise_reduction(working, kernel_size=3)
        operations.append("median_blur(3)")
        working = apply_thresholding(working, mode="adaptive")
        operations.append("adaptive_threshold")
    else:
        raise ImageProcessingError(f"Unknown OCR preprocessing strategy: '{strategy}'")

    proc_height, proc_width = working.shape[:2]
    info: dict[str, Any] = {
        "strategy": strategy,
        "operations_applied": operations,
        "original_width": orig_width,
        "original_height": orig_height,
        "processed_width": proc_width,
        "processed_height": proc_height,
        "scale_x": applied_scale_x,
        "scale_y": applied_scale_y,
    }
    return working, info


def save_processed_image(
    image: np.ndarray,
    output_path: str | Path,
    *,
    source_path: str | Path | None = None,
) -> Path:
    """Save a processed image to a separate path, guarding against overwriting the source."""
    _validate_image_array(image)
    target = Path(output_path)

    if source_path is not None and target.resolve() == Path(source_path).resolve():
        raise ImageProcessingError(
            f"Refusing to overwrite original screenshot at '{source_path}'. "
            "Save processed images to a separate output path."
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    suffix = target.suffix.lower() or ".png"
    encode_ext = suffix if suffix in SUPPORTED_SCREENSHOT_EXTENSIONS else ".png"

    success, buffer = cv2.imencode(encode_ext, image)
    if not success:
        raise ImageProcessingError(f"Failed to encode image for saving to: {target}")

    target.write_bytes(buffer.tobytes())
    return target
