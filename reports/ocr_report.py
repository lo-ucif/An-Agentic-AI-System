"""JSON report exporter for Tesseract OCR results."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from schemas.ocr import OCRResult


def build_ocr_report_payload(ocr_result: OCRResult) -> dict[str, Any]:
    """Convert an OCRResult model into the standardized OCR JSON report dictionary."""
    return {
        "image": {
            "filename": ocr_result.image_filename,
            "path": ocr_result.image_path,
            "width": ocr_result.original_width,
            "height": ocr_result.original_height,
        },
        "ocr": {
            "status": ocr_result.status,
            "language": ocr_result.language,
            "preprocessing_strategy": ocr_result.preprocessing_strategy,
            "processed_image_path": ocr_result.processed_image_path,
            "detected_elements": len(ocr_result.elements),
            "extracted_text": ocr_result.extracted_text,
            "elements": [
                {
                    "text": el.text,
                    "confidence": el.confidence,
                    "bounding_box": el.bounding_box.model_dump(),
                    "block_number": el.block_number,
                    "paragraph_number": el.paragraph_number,
                    "line_number": el.line_number,
                }
                for el in ocr_result.elements
            ],
        },
    }


def save_ocr_report(ocr_result: OCRResult, output_path: str | Path) -> Path:
    """Serialize an OCRResult to a UTF-8 JSON file and return the written path."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = build_ocr_report_payload(ocr_result)
    serialized = json.dumps(payload, indent=2, ensure_ascii=False)
    target.write_text(serialized + "\n", encoding="utf-8")
    return target
