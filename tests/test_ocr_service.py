"""Phase 04 tests for Tesseract configuration, OCR extraction, bounding boxes, and confidence."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from config.ocr_settings import OCRConfigurationError, resolve_tesseract_executable
from schemas.ocr import OCRResult
from services.image_service import find_example_screenshots
from services.ocr_service import (
    OCRServiceError,
    compare_preprocessing_strategies,
    extract_ocr_data,
    extract_plain_text,
    run_ocr_pipeline,
)
from utils.image_processing import load_image, prepare_image_for_ocr


def _load_readable_font(size: int = 36) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a clean TrueType font on Windows for realistic OCR unit tests."""
    for candidate in (
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\calibri.ttf"),
    ):
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def _create_ui_screenshot_with_text(target_path: Path) -> Path:
    """Generate a high-contrast synthetic GUI screenshot for deterministic OCR testing."""
    img = Image.new("RGB", (800, 360), color=(245, 247, 250))
    draw = ImageDraw.Draw(img)
    title_font = _load_readable_font(38)
    body_font = _load_readable_font(28)

    draw.text((60, 40), "STUDENT REGISTRATION", fill=(20, 24, 30), font=title_font)
    draw.rectangle([60, 120, 420, 180], fill=(255, 255, 255), outline=(140, 150, 165), width=2)
    draw.text((80, 134), "Full Name", fill=(60, 65, 75), font=body_font)

    # Blue primary button with crisp white text
    draw.rectangle([60, 230, 260, 300], fill=(29, 78, 216))
    draw.text((100, 248), "SUBMIT", fill=(255, 255, 255), font=body_font)

    # Secondary button
    draw.rectangle([300, 230, 500, 300], fill=(229, 231, 235), outline=(156, 163, 175), width=2)
    draw.text((340, 248), "CANCEL", fill=(17, 24, 39), font=body_font)

    img.save(target_path, format="PNG")
    return target_path


def test_missing_tesseract_executable_raises_clear_error(tmp_path: Path) -> None:
    """An invalid TESSERACT_CMD must raise a clear setup error instead of failing silently."""
    fake_exe = tmp_path / "nonexistent" / "tesseract.exe"
    with pytest.raises(OCRConfigurationError, match="TESSERACT_CMD"):
        resolve_tesseract_executable(fake_exe)


def test_ocr_extracts_text_bounding_boxes_and_confidences(tmp_path: Path) -> None:
    """OCR service must extract non-empty text, valid bounding boxes, and confidence scores."""
    screenshot = _create_ui_screenshot_with_text(tmp_path / "ui_form.png")

    result = extract_ocr_data(screenshot)
    assert isinstance(result, OCRResult)
    assert result.status == "success"
    assert result.original_width == 800
    assert result.original_height == 360
    assert len(result.elements) > 0
    assert len(result.confidence_scores) == len(result.elements)
    assert len(result.bounding_boxes) == len(result.elements)

    joined_upper = result.extracted_text.upper()
    assert "STUDENT" in joined_upper
    assert "REGISTRATION" in joined_upper
    assert "SUBMIT" in joined_upper

    for element in result.elements:
        assert element.text.strip() != ""
        assert 0.0 <= element.confidence <= 100.0
        assert 0 <= element.bounding_box.x < 800
        assert 0 <= element.bounding_box.y < 360
        assert element.bounding_box.width > 0
        assert element.bounding_box.height > 0

    plain = extract_plain_text(screenshot)
    assert "SUBMIT" in plain.upper()


def test_upscaled_ocr_preserves_original_coordinates(tmp_path: Path) -> None:
    """Bounding boxes from upscaled preprocessing must map back inside original dimensions."""
    screenshot = _create_ui_screenshot_with_text(tmp_path / "small_ui.png")
    orig_img = load_image(screenshot)
    prepared, prep_info = prepare_image_for_ocr(
        orig_img, strategy="upscale_grayscale", scale_factor=2.0
    )

    result = extract_ocr_data(
        prepared,
        scale_x=float(prep_info["scale_x"]),
        scale_y=float(prep_info["scale_y"]),
        image_path=screenshot,
        original_dimensions=(800, 360),
        preprocessing_strategy="upscale_grayscale",
    )
    assert result.status == "success"
    for box in result.bounding_boxes:
        assert 0 <= box.x + box.width <= 800
        assert 0 <= box.y + box.height <= 360


def test_compare_preprocessing_strategies_and_pipeline(tmp_path: Path) -> None:
    """Strategy comparison and full OCR pipeline should run and save separate artifacts."""
    screenshot = _create_ui_screenshot_with_text(tmp_path / "registration.png")

    comparisons = compare_preprocessing_strategies(
        screenshot, strategies=("original", "grayscale", "otsu")
    )
    assert set(comparisons.keys()) == {"original", "grayscale", "otsu"}
    assert comparisons["grayscale"].status == "success"

    out_dir = tmp_path / "processed_out"
    proc_res, ocr_res, orig_copy, proc_path = run_ocr_pipeline(
        screenshot, output_dir=out_dir, strategy="auto"
    )
    assert proc_res.processing_status == "success"
    assert ocr_res.status == "success"
    assert orig_copy.exists()
    assert proc_path.exists()
    assert orig_copy.resolve() != screenshot.resolve()
    assert proc_path.resolve() != screenshot.resolve()


def test_ocr_rejects_empty_array() -> None:
    """Passing an empty NumPy array to OCR should raise OCRServiceError."""
    import numpy as np

    with pytest.raises(OCRServiceError, match="empty"):
        extract_ocr_data(np.array([], dtype=np.uint8))


def test_integration_with_real_example_screenshots_if_present(tmp_path: Path) -> None:
    """Run OCR pipeline on any real screenshots placed in data/examples/."""
    examples_dir = Path(__file__).resolve().parent.parent / "data" / "examples"
    screenshots = find_example_screenshots(examples_dir)
    if not screenshots:
        pytest.skip("No real screenshots present in data/examples/ yet.")

    for sample in screenshots:
        proc_res, ocr_res, orig_copy, proc_path = run_ocr_pipeline(
            sample, output_dir=tmp_path / sample.stem
        )
        assert proc_res.processing_status == "success"
        assert orig_copy.exists() and proc_path.exists()
        assert ocr_res.status in {"success", "no_text_detected"}
