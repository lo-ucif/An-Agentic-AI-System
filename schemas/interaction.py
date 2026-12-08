"""Pydantic schemas for Playwright browser interaction simulation results."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from schemas.evaluation import EvaluationFinding

InteractionScenarioName = Literal[
    "Button Click Testing",
    "Form Interaction",
    "Input Validation",
    "Navigation Testing",
    "Link Testing",
    "Error Message Detection",
]


class InteractiveElementInfo(BaseModel):
    """Interactive DOM element discovered on the target web page."""

    element_type: Literal["button", "link", "input", "select", "textarea", "form"]
    tag: str = Field(..., min_length=1)
    text: str = Field(default="")
    selector: str = Field(..., min_length=1)
    input_type: str | None = None
    name: str | None = None
    href: str | None = None
    required: bool = False
    disabled: bool = False
    visible: bool = True


class BrowserConsoleError(BaseModel):
    """Console, JavaScript runtime, or HTTP/network error captured during simulation."""

    source: Literal["console", "pageerror", "requestfailed", "http_error"]
    message: str = Field(..., min_length=1)
    url: str | None = None
    status_code: int | None = None


class InteractionStepResult(BaseModel):
    """Outcome of a single safe interaction scenario execution."""

    scenario: InteractionScenarioName
    target: str = Field(..., min_length=1)
    action: str = Field(..., min_length=1)
    status: Literal["passed", "failed", "skipped", "error"]
    details: str = Field(..., min_length=1)
    observed_url: str | None = None
    error_messages: list[str] = Field(default_factory=list)
    screenshot_path: str | None = None
    duration_ms: float = Field(default=0.0, ge=0.0)


class InteractionSimulationResult(BaseModel):
    """Complete structured output from Playwright browser interaction simulation."""

    target_url: str = Field(..., min_length=1)
    status: Literal["success", "partial", "failed"]
    page_title: str = Field(default="")
    final_url: str = Field(default="")
    detected_elements: list[InteractiveElementInfo] = Field(default_factory=list)
    scenarios_executed: list[InteractionStepResult] = Field(default_factory=list)
    console_and_network_errors: list[BrowserConsoleError] = Field(default_factory=list)
    screenshots_captured: list[str] = Field(default_factory=list)
    interaction_logs: list[str] = Field(default_factory=list)
    log_file_path: str | None = None
    behavioral_findings: list[EvaluationFinding] = Field(default_factory=list)
    summary: str = Field(..., min_length=1)
    error_message: str | None = None
