"""Reusable Pydantic schemas for structured usability evaluation outputs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SeverityLevel = Literal["High", "Medium", "Low"]
ConfidenceLevel = Literal["High", "Medium", "Low"]
VerificationStatus = Literal["Verified", "Possible Issue", "Unverified", "Rejected"]


class UsabilityFinding(BaseModel):
    """Structured representation of a single usability finding."""

    issue_id: str = Field(
        ...,
        min_length=1,
        description="Unique identifier for the finding (e.g., 'HEU-001').",
    )
    title: str = Field(
        ...,
        min_length=1,
        description="Concise summary title of the usability issue.",
    )
    description: str = Field(
        ...,
        min_length=1,
        description="Detailed explanation of the issue and its usability impact.",
    )
    evidence: str = Field(
        ...,
        min_length=1,
        description="Observed visual, layout, or interaction evidence supporting the finding.",
    )
    severity: SeverityLevel = Field(
        ...,
        description="Severity rating: High, Medium, or Low.",
    )
    recommendation: str = Field(
        ...,
        min_length=1,
        description="Concrete recommendation explaining how to address the issue.",
    )
    confidence: ConfidenceLevel = Field(
        ...,
        description="Confidence in the finding based on available evidence: High, Medium, or Low.",
    )
    verification_status: VerificationStatus = Field(
        ...,
        description="Verification status: Verified, Possible Issue, Unverified, or Rejected.",
    )


class UsabilityFindingList(BaseModel):
    """Container schema for returning multiple structured usability findings."""

    findings: list[UsabilityFinding] = Field(
        default_factory=list,
        description="List of usability findings produced by an analysis step.",
    )
