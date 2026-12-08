"""Pydantic schemas for image metadata and preprocessing outputs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ProcessingStatus = Literal["success", "failed", "pending"]


class ImageMetadata(BaseModel):
    """Basic validated metadata extracted from a GUI screenshot."""

    filename: str = Field(..., min_length=1, description="Base filename of the image.")
    format: str = Field(..., min_length=1, description="Normalized image format (e.g., PNG, JPEG, WEBP).")
    width: int = Field(..., gt=0, description="Image width in pixels.")
    height: int = Field(..., gt=0, description="Image height in pixels.")
    channels: int = Field(..., ge=1, le=4, description="Number of color channels (e.g., 1, 3, 4).")
    file_size: int = Field(..., gt=0, description="File size in bytes.")


class ImageProcessingResult(BaseModel):
    """Structured result separating original and processed screenshot references."""

    original_image_path: str = Field(..., min_length=1, description="Path to the untouched original screenshot.")
    width: int = Field(..., gt=0, description="Original screenshot width in pixels.")
    height: int = Field(..., gt=0, description="Original screenshot height in pixels.")
    image_format: str = Field(..., min_length=1, description="Detected image format.")
    channels: int = Field(..., ge=1, le=4, description="Number of color channels in the original image.")
    processed_image_path: str | None = Field(
        default=None,
        description="Path to the separately saved processed image, if written to disk.",
    )
    processing_status: ProcessingStatus = Field(
        ...,
        description="Status of the image processing step: success, failed, or pending.",
    )
    metadata: ImageMetadata | None = Field(
        default=None,
        description="Full extracted metadata for the original screenshot.",
    )
    operations_applied: list[str] = Field(
        default_factory=list,
        description="Ordered list of preprocessing operations applied.",
    )
    scale_factor: float = Field(
        default=1.0,
        gt=0.0,
        description="Resize ratio applied relative to the original screenshot.",
    )
    error_message: str | None = Field(
        default=None,
        description="Error details if processing failed.",
    )
