"""Pydantic schemas for structured Tesseract OCR extraction results."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

OCRStatus = Literal["success", "no_text_detected", "failed"]


class BoundingBox(BaseModel):
    """Pixel bounding box relative to the original screenshot dimensions."""

    x: int = Field(..., ge=0, description="Left X coordinate in original screenshot pixels.")
    y: int = Field(..., ge=0, description="Top Y coordinate in original screenshot pixels.")
    width: int = Field(..., ge=0, description="Bounding box width in original screenshot pixels.")
    height: int = Field(..., ge=0, description="Bounding box height in original screenshot pixels.")


class OCRTextElement(BaseModel):
    """Word-level OCR detection with confidence, bounding box, and layout grouping."""

    text: str = Field(..., min_length=1, description="Recognized non-empty text token.")
    confidence: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Tesseract word confidence score (0-100). Low values do not automatically mean incorrect text.",
    )
    bounding_box: BoundingBox = Field(..., description="Word coordinates in the original screenshot.")
    block_number: int = Field(..., ge=0, description="Tesseract block index.")
    paragraph_number: int = Field(..., ge=0, description="Tesseract paragraph index.")
    line_number: int = Field(..., ge=0, description="Tesseract line index.")


class OCRResult(BaseModel):
    """Complete structured OCR output for a GUI screenshot."""

    image_filename: str = Field(..., min_length=1, description="Original screenshot filename.")
    image_path: str = Field(..., min_length=1, description="Original screenshot path.")
    original_width: int = Field(..., gt=0, description="Original screenshot width in pixels.")
    original_height: int = Field(..., gt=0, description="Original screenshot height in pixels.")
    extracted_text: str = Field(default="", description="Reconstructed plain text extracted by OCR.")
    elements: list[OCRTextElement] = Field(
        default_factory=list,
        description="Detected word-level OCR elements with coordinates and confidence.",
    )
    confidence_scores: list[float] = Field(
        default_factory=list,
        description="List of confidence scores corresponding to detected elements.",
    )
    bounding_boxes: list[BoundingBox] = Field(
        default_factory=list,
        description="List of bounding boxes in original screenshot coordinates.",
    )
    status: OCRStatus = Field(..., description="OCR processing status.")
    language: str = Field(default="eng", description="Tesseract language used.")
    preprocessing_strategy: str = Field(
        default="original",
        description="Preprocessing strategy used prior to OCR.",
    )
    processed_image_path: str | None = Field(
        default=None,
        description="Path to the preprocessed image saved separately, if applicable.",
    )
    error_message: str | None = Field(
        default=None,
        description="Error message if OCR processing failed.",
    )
