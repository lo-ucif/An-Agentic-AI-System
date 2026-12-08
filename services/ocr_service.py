"""Tesseract OCR service using pytesseract.image_to_data()."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytesseract
from pytesseract import Output

from config.ocr_settings import (
    OCRConfigurationError,
    OCRSettings,
    configure_pytesseract,
)
from schemas.image import ImageProcessingResult
from schemas.ocr import BoundingBox, OCRResult, OCRTextElement
from services.image_service import load_image_metadata
from utils.image_processing import (
    OCRPreprocessingStrategy,
    load_image,
    prepare_image_for_ocr,
    save_processed_image,
)

DEFAULT_OUTPUT_ROOT = Path(__file__).resolve().parent.parent / "data" / "processed"


class OCRServiceError(RuntimeError):
    """Raised when Tesseract OCR execution or input handling fails."""


def _prepare_array_for_tesseract(image: np.ndarray) -> np.ndarray:
    """Convert OpenCV BGR/BGRA array into RGB or 2D grayscale for pytesseract."""
    if not isinstance(image, np.ndarray) or image.size == 0:
        raise OCRServiceError("Cannot run OCR on an empty image array.")
    if image.ndim == 2:
        return image
    if image.ndim == 3:
        channels = image.shape[2]
        if channels == 1:
            return image[:, :, 0]
        if channels == 3:
            return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        if channels == 4:
            return cv2.cvtColor(image, cv2.COLOR_BGRA2RGB)
    raise OCRServiceError(f"Unsupported image shape for OCR: {image.shape}")


def _parse_confidence(raw_conf: Any) -> float | None:
    """Parse pytesseract confidence value, returning None for non-word rows (-1)."""
    try:
        conf = float(raw_conf)
    except (TypeError, ValueError):
        return None
    if conf < 0:
        return None
    return max(0.0, min(100.0, round(conf, 2)))


def _reconstruct_plain_text(elements: list[OCRTextElement]) -> str:
    """Reconstruct readable line-grouped plain text from detected OCR elements."""
    if not elements:
        return ""

    lines: list[str] = []
    current_group: tuple[int, int, int] | None = None
    current_words: list[str] = []

    for elem in elements:
        group = (elem.block_number, elem.paragraph_number, elem.line_number)
        if current_group is None or group != current_group:
            if current_words:
                lines.append(" ".join(current_words))
            current_group = group
            current_words = [elem.text]
        else:
            current_words.append(elem.text)

    if current_words:
        lines.append(" ".join(current_words))

    return "\n".join(lines)


def _scale_box_to_original(
    left: int,
    top: int,
    width: int,
    height: int,
    *,
    scale_x: float,
    scale_y: float,
    original_width: int,
    original_height: int,
) -> BoundingBox:
    """Map bounding box coordinates from preprocessed image space back to original pixels."""
    if scale_x <= 0 or scale_y <= 0:
        raise OCRServiceError(
            f"Scale factors must be positive, got scale_x={scale_x}, scale_y={scale_y}."
        )

    orig_x = max(0, min(original_width - 1, int(round(left / scale_x))))
    orig_y = max(0, min(original_height - 1, int(round(top / scale_y))))
    orig_w = max(0, min(original_width - orig_x, int(round(width / scale_x))))
    orig_h = max(0, min(original_height - orig_y, int(round(height / scale_y))))
    return BoundingBox(x=orig_x, y=orig_y, width=orig_w, height=orig_h)


def extract_ocr_data(
    image_or_path: np.ndarray | str | Path,
    *,
    language: str | None = None,
    oem: int | None = None,
    psm: int | None = None,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
    min_confidence: float = -1.0,
    image_path: str | Path | None = None,
    original_dimensions: tuple[int, int] | None = None,
    preprocessing_strategy: str = "original",
    processed_image_path: str | Path | None = None,
    ocr_settings: OCRSettings | None = None,
) -> OCRResult:
    """Extract word-level text, confidence scores, and bounding boxes using image_to_data."""
    try:
        configured = configure_pytesseract(ocr_settings)
    except OCRConfigurationError as exc:
        raise OCRServiceError(str(exc)) from exc

    if isinstance(image_or_path, (str, Path)):
        resolved_path = Path(image_or_path)
        image_array = load_image(resolved_path)
        source_path_str = str(image_path or resolved_path)
        source_filename = Path(source_path_str).name
    else:
        image_array = image_or_path
        source_path_str = str(image_path or "in_memory_image.png")
        source_filename = Path(source_path_str).name

    ts_image = _prepare_array_for_tesseract(image_array)
    proc_h, proc_w = ts_image.shape[:2]

    if original_dimensions is not None:
        orig_w, orig_h = original_dimensions
    else:
        orig_w = max(1, int(round(proc_w / scale_x)))
        orig_h = max(1, int(round(proc_h / scale_y)))

    target_lang = language or configured.language
    target_oem = configured.oem if oem is None else oem
    target_psm = configured.psm if psm is None else psm
    config_flag = f"--oem {target_oem} --psm {target_psm}"

    try:
        raw_data = pytesseract.image_to_data(
            ts_image,
            lang=target_lang,
            config=config_flag,
            output_type=Output.DICT,
        )
    except pytesseract.TesseractNotFoundError as exc:
        raise OCRServiceError(f"Tesseract binary not found: {exc}") from exc
    except pytesseract.TesseractError as exc:
        raise OCRServiceError(f"Tesseract OCR execution failed: {exc}") from exc
    except Exception as exc:
        raise OCRServiceError(f"Unexpected OCR failure: {exc}") from exc

    texts = raw_data.get("text", [])
    confs = raw_data.get("conf", [])
    lefts = raw_data.get("left", [])
    tops = raw_data.get("top", [])
    widths = raw_data.get("width", [])
    heights = raw_data.get("height", [])
    blocks = raw_data.get("block_num", [])
    pars = raw_data.get("par_num", [])
    lines = raw_data.get("line_num", [])

    elements: list[OCRTextElement] = []
    for idx, raw_text in enumerate(texts):
        cleaned = str(raw_text).strip()
        if not cleaned:
            continue

        confidence = _parse_confidence(confs[idx] if idx < len(confs) else -1)
        if confidence is None:
            continue
        if min_confidence >= 0.0 and confidence < min_confidence:
            continue

        bbox = _scale_box_to_original(
            int(lefts[idx]),
            int(tops[idx]),
            int(widths[idx]),
            int(heights[idx]),
            scale_x=scale_x,
            scale_y=scale_y,
            original_width=orig_w,
            original_height=orig_h,
        )
        if bbox.width <= 0 or bbox.height <= 0:
            continue

        elements.append(
            OCRTextElement(
                text=cleaned,
                confidence=confidence,
                bounding_box=bbox,
                block_number=max(0, int(blocks[idx])),
                paragraph_number=max(0, int(pars[idx])),
                line_number=max(0, int(lines[idx])),
            )
        )

    extracted_text = _reconstruct_plain_text(elements)
    status = "success" if elements else "no_text_detected"

    return OCRResult(
        image_filename=source_filename,
        image_path=source_path_str,
        original_width=orig_w,
        original_height=orig_h,
        extracted_text=extracted_text,
        elements=elements,
        confidence_scores=[el.confidence for el in elements],
        bounding_boxes=[el.bounding_box for el in elements],
        status=status,
        language=target_lang,
        preprocessing_strategy=preprocessing_strategy,
        processed_image_path=str(processed_image_path) if processed_image_path else None,
    )


def extract_plain_text(
    image_or_path: np.ndarray | str | Path,
    *,
    language: str | None = None,
    ocr_settings: OCRSettings | None = None,
) -> str:
    """Extract plain text from a screenshot using image_to_data under the hood."""
    result = extract_ocr_data(
        image_or_path,
        language=language,
        ocr_settings=ocr_settings,
    )
    return result.extracted_text


def compare_preprocessing_strategies(
    image_path: str | Path,
    *,
    strategies: tuple[OCRPreprocessingStrategy, ...] = (
        "original",
        "grayscale",
        "upscale_grayscale",
        "otsu",
        "adaptive",
    ),
    language: str | None = None,
    ocr_settings: OCRSettings | None = None,
) -> dict[str, OCRResult]:
    """Run OCR across multiple preprocessing strategies while keeping original coordinates."""
    path = Path(image_path)
    metadata = load_image_metadata(path)
    original_image = load_image(path)
    results: dict[str, OCRResult] = {}

    for strategy in strategies:
        prepared, prep_info = prepare_image_for_ocr(original_image, strategy=strategy)
        results[strategy] = extract_ocr_data(
            prepared,
            language=language,
            scale_x=float(prep_info["scale_x"]),
            scale_y=float(prep_info["scale_y"]),
            image_path=path,
            original_dimensions=(metadata.width, metadata.height),
            preprocessing_strategy=strategy,
            ocr_settings=ocr_settings,
        )

    return results


def _score_ocr_result(result: OCRResult) -> tuple[int, float]:
    """Score an OCR result for strategy comparison (word count, mean confidence)."""
    if not result.elements:
        return (0, 0.0)
    mean_conf = sum(result.confidence_scores) / len(result.confidence_scores)
    return (len(result.elements), mean_conf)


def run_ocr_pipeline(
    image_path: str | Path,
    *,
    output_dir: str | Path | None = None,
    strategy: OCRPreprocessingStrategy | str = "auto",
    language: str | None = None,
    ocr_settings: OCRSettings | None = None,
) -> tuple[ImageProcessingResult, OCRResult, Path, Path]:
    """Run end-to-end image preparation and OCR without modifying the original file.

    Saves ``original.png`` (an unmodified copy) and ``processed.png`` in ``output_dir``,
    preserving original screenshot coordinates in the returned ``OCRResult``.
    """
    source_path = Path(image_path)
    metadata = load_image_metadata(source_path)
    original_image = load_image(source_path)

    target_dir = (
        Path(output_dir)
        if output_dir is not None
        else DEFAULT_OUTPUT_ROOT / source_path.stem
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    original_copy_path = save_processed_image(
        original_image,
        target_dir / "original.png",
        source_path=source_path,
    )

    if strategy == "auto":
        candidates: tuple[OCRPreprocessingStrategy, ...] = (
            "original",
            "grayscale",
            "upscale_grayscale",
            "adaptive",
        )
        best_strategy: OCRPreprocessingStrategy = "grayscale"
        best_result: OCRResult | None = None
        best_prepared: np.ndarray | None = None
        best_prep_info: dict[str, Any] | None = None

        for candidate in candidates:
            prepared_img, prep_info = prepare_image_for_ocr(
                original_image, strategy=candidate
            )
            ocr_res = extract_ocr_data(
                prepared_img,
                language=language,
                scale_x=float(prep_info["scale_x"]),
                scale_y=float(prep_info["scale_y"]),
                image_path=source_path,
                original_dimensions=(metadata.width, metadata.height),
                preprocessing_strategy=candidate,
                ocr_settings=ocr_settings,
            )
            if best_result is None or _score_ocr_result(ocr_res) > _score_ocr_result(
                best_result
            ):
                best_strategy = candidate
                best_result = ocr_res
                best_prepared = prepared_img
                best_prep_info = prep_info

        assert best_prepared is not None and best_prep_info is not None and best_result is not None
        chosen_strategy = best_strategy
        prepared = best_prepared
        prep_info = best_prep_info
        ocr_result = best_result
    else:
        chosen_strategy = strategy  # type: ignore[assignment]
        prepared, prep_info = prepare_image_for_ocr(
            original_image, strategy=chosen_strategy
        )
        ocr_result = extract_ocr_data(
            prepared,
            language=language,
            scale_x=float(prep_info["scale_x"]),
            scale_y=float(prep_info["scale_y"]),
            image_path=source_path,
            original_dimensions=(metadata.width, metadata.height),
            preprocessing_strategy=chosen_strategy,
            ocr_settings=ocr_settings,
        )

    processed_path = save_processed_image(
        prepared,
        target_dir / "processed.png",
        source_path=source_path,
    )

    ocr_result = ocr_result.model_copy(
        update={
            "processed_image_path": str(processed_path),
            "preprocessing_strategy": chosen_strategy,
        }
    )

    processing_result = ImageProcessingResult(
        original_image_path=str(source_path.resolve()),
        width=metadata.width,
        height=metadata.height,
        image_format=metadata.format,
        channels=metadata.channels,
        processed_image_path=str(processed_path),
        processing_status="success",
        metadata=metadata,
        operations_applied=list(prep_info["operations_applied"]),
        scale_factor=float(prep_info["scale_x"]),
    )

    return processing_result, ocr_result, original_copy_path, processed_path
