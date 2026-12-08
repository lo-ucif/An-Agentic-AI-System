"""Phase 03 Step 2 & Step 3 tests for image preprocessing and measured color analysis."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from checks.color_analysis import (
    ColorAnalysisError,
    get_pixel_rgb,
    sample_foreground_background,
    sample_region_rgb,
)
from utils.image_processing import (
    ImageProcessingError,
    crop_image,
    cv2_to_pillow,
    load_image,
    pillow_to_cv2,
    prepare_image_for_ocr,
    resize_image,
    save_processed_image,
    to_grayscale,
)


def _create_sample_bgr_image(width: int = 200, height: int = 100) -> np.ndarray:
    """Create an in-memory BGR image with distinct colored quadrants."""
    img = np.zeros((height, width, 3), dtype=np.uint8)
    # Top-left quadrant: pure RGB red -> BGR (0, 0, 255)
    img[:50, :100] = (0, 0, 255)
    # Top-right quadrant: pure RGB blue -> BGR (255, 0, 0)
    img[:50, 100:] = (255, 0, 0)
    # Bottom half: light grey -> BGR (230, 230, 230)
    img[50:, :] = (230, 230, 230)
    return img


def test_convert_to_grayscale_preserves_original() -> None:
    """to_grayscale should produce a 2D array without mutating the source image."""
    original = _create_sample_bgr_image()
    original_copy = original.copy()

    gray = to_grayscale(original)
    assert gray.ndim == 2
    assert gray.shape == (100, 200)
    assert np.array_equal(original, original_copy)


def test_resize_image_preserves_aspect_ratio_and_avoids_unnecessary_scaling() -> None:
    """resize_image should keep aspect ratio and skip scaling when bounds already fit."""
    img = _create_sample_bgr_image(width=200, height=100)

    resized, scale = resize_image(img, width=100)
    assert resized.shape[:2] == (50, 100)
    assert scale == pytest.approx(0.5)

    unchanged, noop_scale = resize_image(img, max_width=400, max_height=400)
    assert unchanged.shape[:2] == (100, 200)
    assert noop_scale == pytest.approx(1.0)
    assert unchanged is not img


def test_crop_image_valid_and_invalid_coordinates() -> None:
    """crop_image should return exact sub-regions and reject invalid coordinates."""
    img = _create_sample_bgr_image(width=200, height=100)

    cropped = crop_image(img, x=100, y=0, width=50, height=40)
    assert cropped.shape == (40, 50, 3)
    assert tuple(int(v) for v in cropped[0, 0]) == (255, 0, 0)

    with pytest.raises(ImageProcessingError, match="exceeds image bounds"):
        crop_image(img, x=180, y=0, width=50, height=20)

    with pytest.raises(ImageProcessingError, match="must be positive"):
        crop_image(img, x=0, y=0, width=0, height=20)


def test_cv2_and_pillow_round_trip() -> None:
    """Converting OpenCV -> Pillow -> OpenCV should preserve exact RGB/BGR pixels."""
    bgr = _create_sample_bgr_image(width=80, height=40)
    pil_img = cv2_to_pillow(bgr)
    assert isinstance(pil_img, Image.Image)
    assert pil_img.mode == "RGB"
    assert pil_img.getpixel((10, 10)) == (255, 0, 0)

    round_trip = pillow_to_cv2(pil_img)
    assert np.array_equal(round_trip, bgr)


def test_prepare_image_for_ocr_and_save_separately(tmp_path: Path) -> None:
    """prepare_image_for_ocr and save_processed_image must not overwrite original files."""
    bgr = _create_sample_bgr_image(width=200, height=100)
    src_path = tmp_path / "original_screen.png"
    cv2_to_pillow(bgr).save(src_path)

    loaded = load_image(src_path)
    prepared, info = prepare_image_for_ocr(loaded, strategy="upscale_grayscale")
    assert prepared.ndim == 2
    assert info["scale_x"] == pytest.approx(2.0)
    assert info["processed_height"] == 200

    with pytest.raises(ImageProcessingError, match="Refusing to overwrite"):
        save_processed_image(prepared, src_path, source_path=src_path)

    out_path = tmp_path / "processed" / "processed.png"
    saved = save_processed_image(prepared, out_path, source_path=src_path)
    assert saved.exists()


def test_color_analysis_pixel_and_foreground_background_sampling() -> None:
    """Color analysis should return exact measured RGB tuples from pixel or box coords."""
    img = _create_sample_bgr_image(width=200, height=100)

    assert get_pixel_rgb(img, 10, 10) == (255, 0, 0)
    assert get_pixel_rgb(img, 150, 10) == (0, 0, 255)
    assert sample_region_rgb(img, 10, 60, 40, 20) == (230, 230, 230)

    sampled = sample_foreground_background(
        img,
        foreground=(10, 10),
        background=(10, 60, 40, 20),
    )
    assert sampled == {
        "foreground_rgb": (255, 0, 0),
        "background_rgb": (230, 230, 230),
    }

    with pytest.raises(ColorAnalysisError, match="out of bounds"):
        get_pixel_rgb(img, 999, 10)
