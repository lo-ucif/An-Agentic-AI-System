"""Pydantic schemas for the Perception Agent structured Vision output."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class DetectedComponent(BaseModel):
    """Single UI component observed in a graphical interface screenshot."""

    element_id: str = Field(..., min_length=1, description="Unique element ID (e.g., 'BTN-001').")
    component_type: str = Field(
        ...,
        min_length=1,
        description="Component category (button, input, navigation, image, heading, etc.).",
    )
    label: str | None = Field(
        default=None,
        description="Exact visible label, placeholder, or text; null if unlabelled.",
    )
    region: str = Field(
        ...,
        min_length=1,
        description="Screen location where the component appears.",
    )
    state: str = Field(
        default="default",
        description="Observed visual state (default, active, disabled, error, unknown).",
    )
    notes: str | None = Field(
        default=None,
        description="Additional factual observation without evaluative claims.",
    )


class PerceptionOutput(BaseModel):
    """Structured inventory of UI components, layout, and hierarchy from a screenshot."""

    screen_summary: str = Field(
        ...,
        min_length=1,
        description="Concise factual summary of the visible interface.",
    )
    apparent_domain: str = Field(
        default="Unknown",
        description="Apparent application domain or Unknown.",
    )
    theme_appearance: Literal["light", "dark", "mixed", "unknown"] = Field(
        default="unknown",
        description="Observed visual theme appearance.",
    )
    layout_description: str = Field(
        ...,
        min_length=1,
        description="Factual description of page sections, alignment, and grouping.",
    )
    visual_hierarchy: str = Field(
        ...,
        min_length=1,
        description="Description of visual focal point, primary CTAs, and secondary content.",
    )
    dominant_colors: list[str] = Field(
        default_factory=list,
        description="Observed background, surface, text, and accent colors.",
    )
    buttons: list[DetectedComponent] = Field(
        default_factory=list,
        description="Detected buttons and clickable action controls.",
    )
    inputs: list[DetectedComponent] = Field(
        default_factory=list,
        description="Detected form inputs, checkboxes, dropdowns, and toggles.",
    )
    navigation: list[DetectedComponent] = Field(
        default_factory=list,
        description="Detected navigation bars, links, tabs, and menus.",
    )
    images: list[DetectedComponent] = Field(
        default_factory=list,
        description="Detected images, logos, icons, and illustrations.",
    )
    text_elements: list[DetectedComponent] = Field(
        default_factory=list,
        description="Detected headings, body text, labels, and status/error text.",
    )
    observations: list[str] = Field(
        default_factory=list,
        description="Additional factual visual observations or legibility limitations.",
    )
