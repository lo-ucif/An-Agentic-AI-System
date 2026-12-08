"""Screenshot annotation service for drawing OCR bounding boxes and labels."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from schemas.ocr import OCRResult
from services.image_service import SUPPORTED_SCREENSHOT_EXTENSIONS, validate_image_file


class AnnotationServiceError(RuntimeError):
    """Raised when creating or saving an annotated screenshot fails."""


def annotate_ocr_screenshot(
    image_path: str | Path,
    ocr_result: OCRResult,
    output_path: str | Path,
    *,
    box_color: tuple[int, int, int] = (220, 38, 38),
    label_bg_color: tuple[int, int, int] = (220, 38, 38),
    label_text_color: tuple[int, int, int] = (255, 255, 255),
    show_confidence: bool = True,
) -> Path:
    """Draw bounding boxes and recognized OCR labels on a copy of the screenshot.

    Never overwrites or modifies the original screenshot file.
    """
    source = validate_image_file(
        image_path, allowed_extensions=SUPPORTED_SCREENSHOT_EXTENSIONS
    )
    target = Path(output_path)

    if target.resolve() == source.resolve():
        raise AnnotationServiceError(
            f"Refusing to overwrite original screenshot at '{source}'. "
            "Save annotated.png to a separate output path."
        )

    target.parent.mkdir(parents=True, exist_ok=True)

    try:
        with Image.open(source) as opened:
            canvas = opened.convert("RGB").copy()
    except OSError as exc:
        raise AnnotationServiceError(
            f"Failed to open source screenshot '{source}' for annotation: {exc}"
        ) from exc

    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    img_w, img_h = canvas.size

    for element in ocr_result.elements:
        box = element.bounding_box
        x1 = max(0, min(img_w - 1, box.x))
        y1 = max(0, min(img_h - 1, box.y))
        x2 = max(x1 + 1, min(img_w - 1, box.x + box.width))
        y2 = max(y1 + 1, min(img_h - 1, box.y + box.height))

        draw.rectangle([x1, y1, x2, y2], outline=box_color, width=2)

        caption = (
            f"{element.text} ({element.confidence:.0f}%)"
            if show_confidence
            else element.text
        )
        text_bbox = draw.textbbox((0, 0), caption, font=font)
        text_w = text_bbox[2] - text_bbox[0]
        text_h = text_bbox[3] - text_bbox[1]
        pad = 2

        label_x1 = min(x1, max(0, img_w - text_w - 2 * pad - 1))
        label_y1 = y1 - text_h - 2 * pad - 2
        if label_y1 < 0:
            label_y1 = min(img_h - text_h - 2 * pad - 1, y2 + 2)

        label_x2 = min(img_w - 1, label_x1 + text_w + 2 * pad)
        label_y2 = min(img_h - 1, label_y1 + text_h + 2 * pad)

        draw.rectangle([label_x1, label_y1, label_x2, label_y2], fill=label_bg_color)
        draw.text(
            (label_x1 + pad, label_y1 + pad),
            caption,
            fill=label_text_color,
            font=font,
        )

    canvas.save(target, format="PNG")
    return target
