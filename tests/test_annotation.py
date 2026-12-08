"""Phase 04 Step 5 & Step 6 tests for screenshot annotation and OCR JSON report export."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from reports.ocr_report import build_ocr_report_payload, save_ocr_report
from services.annotation_service import AnnotationServiceError, annotate_ocr_screenshot
from services.ocr_service import run_ocr_pipeline
from tests.test_ocr_service import _create_ui_screenshot_with_text


def test_annotate_screenshot_and_export_ocr_json(tmp_path: Path) -> None:
    """Full artifact workflow should produce original.png, processed.png, annotated.png, and ocr_result.json."""
    source_path = _create_ui_screenshot_with_text(tmp_path / "registration.png")
    source_bytes_before = source_path.read_bytes()

    out_dir = tmp_path / "artifacts"
    _, ocr_result, original_copy, processed_path = run_ocr_pipeline(
        source_path, output_dir=out_dir, strategy="grayscale"
    )

    annotated_path = annotate_ocr_screenshot(
        original_copy, ocr_result, out_dir / "annotated.png"
    )
    json_path = save_ocr_report(ocr_result, out_dir / "ocr_result.json")

    assert original_copy.name == "original.png" and original_copy.exists()
    assert processed_path.name == "processed.png" and processed_path.exists()
    assert annotated_path.name == "annotated.png" and annotated_path.exists()
    assert json_path.name == "ocr_result.json" and json_path.exists()

    # Original screenshot file must remain untouched.
    assert source_path.read_bytes() == source_bytes_before

    # Annotated image must visibly differ from the original screenshot because boxes/labels are drawn.
    with Image.open(original_copy) as orig_img, Image.open(annotated_path) as ann_img:
        assert orig_img.size == ann_img.size
        assert not np.array_equal(np.asarray(orig_img.convert("RGB")), np.asarray(ann_img.convert("RGB")))

    # Verify JSON structure and validity.
    parsed = json.loads(json_path.read_text(encoding="utf-8"))
    assert parsed["image"]["filename"] == "registration.png"
    assert parsed["image"]["width"] == 800
    assert parsed["image"]["height"] == 360
    assert parsed["ocr"]["status"] == "success"
    assert parsed["ocr"]["detected_elements"] == len(ocr_result.elements)
    assert parsed["ocr"]["detected_elements"] > 0

    first_elem = parsed["ocr"]["elements"][0]
    assert "text" in first_elem
    assert "confidence" in first_elem
    assert set(first_elem["bounding_box"].keys()) == {"x", "y", "width", "height"}


def test_annotate_refuses_to_overwrite_source_image(tmp_path: Path) -> None:
    """annotate_ocr_screenshot must refuse writing over the input screenshot."""
    source_path = _create_ui_screenshot_with_text(tmp_path / "screen.png")
    _, ocr_result, _, _ = run_ocr_pipeline(source_path, output_dir=tmp_path / "out")

    with pytest.raises(AnnotationServiceError, match="Refusing to overwrite"):
        annotate_ocr_screenshot(source_path, ocr_result, source_path)


def test_build_ocr_report_payload_serializable(tmp_path: Path) -> None:
    """build_ocr_report_payload should always produce JSON-serializable structures."""
    source_path = _create_ui_screenshot_with_text(tmp_path / "screen.png")
    _, ocr_result, _, _ = run_ocr_pipeline(source_path, output_dir=tmp_path / "out")

    payload = build_ocr_report_payload(ocr_result)
    dumped = json.dumps(payload)
    assert isinstance(dumped, str)
    assert '"status": "success"' in dumped
