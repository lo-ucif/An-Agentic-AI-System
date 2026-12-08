"""Basic measured color sampling helpers for GUI screenshots.

Provides factual RGB sampling at explicit pixel coordinates or bounding regions.
Full accessibility contrast evaluation is deferred to later phases.
"""

from __future__ import annotations

from typing import Literal

import numpy as np


class ColorAnalysisError(ValueError):
    """Raised when color sampling coordinates or image inputs are invalid."""


def _validate_color_image(image: np.ndarray) -> None:
    """Validate that an image array is non-empty and 2D or 3D."""
    if not isinstance(image, np.ndarray) or image.size == 0:
        raise ColorAnalysisError("Image array is empty or invalid.")
    if image.ndim not in (2, 3):
        raise ColorAnalysisError(f"Expected 2D or 3D image array, got {image.ndim}D.")


def _pixel_to_rgb(pixel: np.ndarray | np.integer | int) -> tuple[int, int, int]:
    """Convert a single OpenCV pixel (Gray, BGR, or BGRA) into an (R, G, B) tuple."""
    if np.ndim(pixel) == 0:
        val = int(pixel)
        return (val, val, val)

    arr = np.asarray(pixel).ravel()
    if arr.size == 1:
        val = int(arr[0])
        return (val, val, val)
    if arr.size >= 3:
        # OpenCV stores color pixels in BGR(A) channel order.
        return (int(arr[2]), int(arr[1]), int(arr[0]))

    raise ColorAnalysisError(f"Unsupported pixel channel layout of size {arr.size}.")


def get_pixel_rgb(image: np.ndarray, x: int, y: int) -> tuple[int, int, int]:
    """Extract the measured ``(R, G, B)`` color value at pixel coordinate ``(x, y)``."""
    _validate_color_image(image)
    height, width = image.shape[:2]

    if x < 0 or y < 0 or x >= width or y >= height:
        raise ColorAnalysisError(
            f"Pixel coordinate ({x}, {y}) is out of bounds for image size ({width}x{height})."
        )

    return _pixel_to_rgb(image[y, x])


def sample_region_rgb(
    image: np.ndarray,
    x: int,
    y: int,
    width: int,
    height: int,
    *,
    method: Literal["median", "mean"] = "median",
) -> tuple[int, int, int]:
    """Sample a representative measured ``(R, G, B)`` color across a rectangular region."""
    _validate_color_image(image)
    img_height, img_width = image.shape[:2]

    if width <= 0 or height <= 0:
        raise ColorAnalysisError(
            f"Sample region width and height must be positive, got ({width}, {height})."
        )
    if x < 0 or y < 0 or x + width > img_width or y + height > img_height:
        raise ColorAnalysisError(
            f"Sample region (x={x}, y={y}, width={width}, height={height}) "
            f"exceeds image bounds ({img_width}x{img_height})."
        )

    region = image[y : y + height, x : x + width]
    if region.ndim == 2:
        flat = region.reshape(-1)
        agg = float(np.median(flat) if method == "median" else np.mean(flat))
        val = int(round(agg))
        return (val, val, val)

    flat = region.reshape(-1, region.shape[2])
    if method == "median":
        sampled = np.median(flat, axis=0)
    elif method == "mean":
        sampled = np.mean(flat, axis=0)
    else:
        raise ColorAnalysisError(f"Unsupported sampling method: '{method}'")

    return _pixel_to_rgb(np.round(sampled).astype(np.uint8))


def sample_foreground_background(
    image: np.ndarray,
    foreground: tuple[int, int] | tuple[int, int, int, int],
    background: tuple[int, int] | tuple[int, int, int, int],
    *,
    method: Literal["median", "mean"] = "median",
) -> dict[str, tuple[int, int, int]]:
    """Sample measured foreground and background RGB values from coordinates or boxes.

    Each target may be either ``(x, y)`` for a single pixel or ``(x, y, width, height)``
    for a rectangular region.
    """
    fg_rgb = _sample_target(image, foreground, method=method, role="foreground")
    bg_rgb = _sample_target(image, background, method=method, role="background")
    return {
        "foreground_rgb": fg_rgb,
        "background_rgb": bg_rgb,
    }


def _sample_target(
    image: np.ndarray,
    coords: tuple[int, int] | tuple[int, int, int, int],
    *,
    method: Literal["median", "mean"],
    role: str,
) -> tuple[int, int, int]:
    """Dispatch single-pixel or rectangular sampling based on coordinate tuple length."""
    if len(coords) == 2:
        return get_pixel_rgb(image, coords[0], coords[1])
    if len(coords) == 4:
        return sample_region_rgb(
            image, coords[0], coords[1], coords[2], coords[3], method=method
        )
    raise ColorAnalysisError(
        f"Invalid {role} coordinate tuple {coords}: expected (x, y) or (x, y, width, height)."
    )
