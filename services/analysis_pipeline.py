"""End-to-end screenshot analysis pipeline bridging Phases 01-04 and optional LLM agents."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from checks.color_analysis import ColorAnalysisError, sample_region_rgb
from config.settings import ConfigurationError, Settings, load_settings
from reports.ocr_report import save_ocr_report
from schemas.ocr import OCRResult
from services.annotation_service import AnnotationServiceError, annotate_ocr_screenshot
from services.image_service import (
    ImageServiceError,
    load_image_as_data_url,
    load_image_metadata,
)
from services.llm_service import LLMService, LLMServiceError
from services.ocr_service import OCRServiceError, run_ocr_pipeline
from services.schemas import UsabilityFinding, UsabilityFindingList
from utils.image_processing import ImageProcessingError, load_image

DEFAULT_UPLOADS_ROOT = Path(__file__).resolve().parent.parent / "data" / "processed" / "uploads"


class ValidationSummarySchema(BaseModel):
    """Structured final evaluation summary produced when LLM agents are active."""

    overall_score: int = Field(..., ge=0, le=100)
    general_evaluation: str = Field(..., min_length=1)
    final_conclusion: str = Field(..., min_length=1)


def _elapsed_ms(start_time: float) -> float:
    return round((perf_counter() - start_time) * 1000.0, 2)


def _stage_entry(
    status: str,
    *,
    execution_time_ms: float | None = None,
    description: str | None = None,
    error_message: str | None = None,
) -> dict[str, Any]:
    entry: dict[str, Any] = {"status": status}
    if execution_time_ms is not None:
        entry["execution_time_ms"] = execution_time_ms
    if description is not None:
        entry["description"] = description
    if error_message is not None:
        entry["error_message"] = error_message
    return entry


def _sample_color_evidence(image_path: Path, ocr_result: OCRResult | None) -> dict[str, Any]:
    """Sample measured RGB colors across the screenshot canvas and top OCR regions."""
    image = load_image(image_path)
    img_h, img_w = image.shape[:2]
    canvas_rgb = sample_region_rgb(image, 0, 0, img_w, img_h, method="median")

    samples: list[dict[str, Any]] = []
    if ocr_result and ocr_result.elements:
        for elem in ocr_result.elements[:10]:
            box = elem.bounding_box
            x = max(0, min(img_w - 1, box.x))
            y = max(0, min(img_h - 1, box.y))
            w = max(1, min(img_w - x, box.width))
            h = max(1, min(img_h - y, box.height))
            rgb = sample_region_rgb(image, x, y, w, h, method="median")
            samples.append(
                {
                    "text": elem.text,
                    "bounding_box": {"x": x, "y": y, "width": w, "height": h},
                    "median_rgb": list(rgb),
                }
            )

    return {
        "canvas_median_rgb": list(canvas_rgb),
        "element_samples": samples,
    }


def _classify_score(score: int) -> str:
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 50:
        return "Medium"
    return "Poor"


def _load_prompt_text(settings: Settings, filename: str) -> str:
    prompt_path = settings.prompts_dir / filename
    if not prompt_path.exists():
        return ""
    return prompt_path.read_text(encoding="utf-8")


def _run_vision_findings_agent(
    llm: LLMService,
    *,
    data_url: str,
    system_prompt: str,
    user_prompt: str,
) -> list[UsabilityFinding]:
    structured_client = llm.get_client().with_structured_output(UsabilityFindingList)
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(
            content=[
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": data_url}},
            ]
        ),
    ]
    result = llm._invoke_safely(structured_client, messages, is_vision=True)
    if not isinstance(result, UsabilityFindingList):
        raise LLMServiceError(
            f"Expected UsabilityFindingList from vision agent, received {type(result).__name__}."
        )
    return list(result.findings)


def _run_llm_evaluation(
    *,
    settings: Settings,
    image_path: Path,
    ocr_result: OCRResult | None,
    color_evidence: dict[str, Any],
    stages: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Execute optional vision LLM evaluation stages when API credentials are configured."""
    llm = LLMService(settings=settings)
    data_url, _ = load_image_as_data_url(image_path)

    ocr_summary = (
        {
            "status": ocr_result.status,
            "extracted_text": ocr_result.extracted_text[:2000],
            "element_count": len(ocr_result.elements),
        }
        if ocr_result is not None
        else {"status": "unavailable", "extracted_text": "", "element_count": 0}
    )
    shared_context = (
        f"Measured color samples: {color_evidence}\n"
        f"OCR summary: {ocr_summary}\n"
        "Analyze the attached GUI screenshot carefully and return structured findings."
    )

    agent_specs = [
        ("accessibility_analysis", "Accessibility Agent", "accessibility.md"),
        ("layout_analysis", "Layout Analysis Agent", "layout.md"),
        ("usability_heuristics", "Heuristic Evaluation Agent", "heuristic.md"),
    ]

    all_findings: list[UsabilityFinding] = []
    agent_results: list[dict[str, Any]] = []

    for stage_id, agent_name, prompt_file in agent_specs:
        t0 = perf_counter()
        try:
            system_prompt = _load_prompt_text(settings, prompt_file)
            findings = _run_vision_findings_agent(
                llm,
                data_url=data_url,
                system_prompt=system_prompt,
                user_prompt=shared_context,
            )
            elapsed = _elapsed_ms(t0)
            all_findings.extend(findings)
            stages[stage_id] = _stage_entry("Completed", execution_time_ms=elapsed)
            agent_results.append(
                {
                    "agent_name": agent_name,
                    "status": "Completed",
                    "execution_time_ms": elapsed,
                    "summary": f"Identified {len(findings)} finding(s).",
                    "findings": [f.model_dump() for f in findings],
                }
            )
        except LLMServiceError as exc:
            elapsed = _elapsed_ms(t0)
            stages[stage_id] = _stage_entry(
                "Failed",
                execution_time_ms=elapsed,
                error_message=str(exc),
            )
            agent_results.append(
                {
                    "agent_name": agent_name,
                    "status": "Failed",
                    "execution_time_ms": elapsed,
                    "summary": str(exc),
                    "findings": [],
                }
            )

    t_val = perf_counter()
    if not all_findings and all(a["status"] == "Failed" for a in agent_results):
        stages["final_validation"] = _stage_entry(
            "Failed",
            execution_time_ms=_elapsed_ms(t_val),
            error_message="Upstream LLM evaluation stages failed.",
        )
        return {
            "usability_score": None,
            "issues": None,
            "recommendations": None,
            "agent_results": agent_results,
            "final_conclusion": None,
        }

    try:
        validation_prompt = _load_prompt_text(settings, "validation.md")
        summary_prompt = (
            f"{validation_prompt}\n\n"
            "Given the validated findings below, produce an overall usability score (0-100), "
            "a one-sentence general evaluation, and a concise final conclusion.\n"
            f"Findings: {[f.model_dump() for f in all_findings]}"
        )
        summary = llm.send_structured(summary_prompt, ValidationSummarySchema)
        val_elapsed = _elapsed_ms(t_val)
        stages["final_validation"] = _stage_entry("Completed", execution_time_ms=val_elapsed)

        recommendations = [
            {
                "id": f"REC-{idx + 1:03d}",
                "title": finding.title,
                "priority": finding.severity,
                "description": finding.recommendation,
                "related_issue_ids": [finding.issue_id],
                "expected_impact": None,
            }
            for idx, finding in enumerate(all_findings)
        ]

        return {
            "usability_score": {
                "overall_score": summary.overall_score,
                "classification": _classify_score(summary.overall_score),
                "general_evaluation": summary.general_evaluation,
            },
            "issues": [f.model_dump() for f in all_findings],
            "recommendations": recommendations,
            "agent_results": agent_results,
            "final_conclusion": summary.final_conclusion,
        }
    except LLMServiceError as exc:
        stages["final_validation"] = _stage_entry(
            "Failed",
            execution_time_ms=_elapsed_ms(t_val),
            error_message=str(exc),
        )
        return {
            "usability_score": None,
            "issues": [f.model_dump() for f in all_findings] if all_findings else None,
            "recommendations": None,
            "agent_results": agent_results,
            "final_conclusion": None,
        }


def run_screenshot_analysis(
    image_path: Path,
    *,
    analysis_id: str | None = None,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Run local image, color, OCR, annotation, and optional LLM evaluation stages."""
    run_id = analysis_id or f"run-{uuid4().hex[:12]}"
    run_dir = output_dir or (DEFAULT_UPLOADS_ROOT / run_id)
    run_dir.mkdir(parents=True, exist_ok=True)

    stages: dict[str, dict[str, Any]] = {}

    # Stage 1: Image Loading & Metadata Validation
    t_load = perf_counter()
    metadata = load_image_metadata(image_path)
    stages["image_loading"] = _stage_entry(
        "Completed",
        execution_time_ms=_elapsed_ms(t_load),
    )

    # Stages 2, 4, 5: Image Processing, OCR Extraction, Bounding Box Annotation
    processing_result = None
    ocr_result: OCRResult | None = None
    annotated_image_base64: str | None = None
    color_evidence: dict[str, Any] = {}

    t_ocr = perf_counter()
    try:
        processing_result, ocr_result, _, _ = run_ocr_pipeline(
            image_path,
            output_dir=run_dir,
            strategy="auto",
        )
        ocr_elapsed = _elapsed_ms(t_ocr)
        stages["image_processing"] = _stage_entry(
            "Completed",
            execution_time_ms=ocr_elapsed,
        )
        stages["ocr_text_extraction"] = _stage_entry(
            "Completed",
            execution_time_ms=ocr_elapsed,
        )
        save_ocr_report(ocr_result, run_dir / "ocr_result.json")
    except (OCRServiceError, ImageServiceError, ImageProcessingError) as exc:
        ocr_elapsed = _elapsed_ms(t_ocr)
        stages["image_processing"] = _stage_entry(
            "Failed",
            execution_time_ms=ocr_elapsed,
            error_message=str(exc),
        )
        stages["ocr_text_extraction"] = _stage_entry(
            "Failed",
            execution_time_ms=ocr_elapsed,
            error_message=str(exc),
        )

    # Stage 3: Measured Color Sampling
    t_color = perf_counter()
    try:
        color_evidence = _sample_color_evidence(image_path, ocr_result)
        stages["color_analysis"] = _stage_entry(
            "Completed",
            execution_time_ms=_elapsed_ms(t_color),
        )
    except (ColorAnalysisError, ImageProcessingError) as exc:
        stages["color_analysis"] = _stage_entry(
            "Failed",
            execution_time_ms=_elapsed_ms(t_color),
            error_message=str(exc),
        )

    # Stage 5: Bounding Box Annotation
    t_annot = perf_counter()
    if ocr_result is not None:
        try:
            annotated_path = annotate_ocr_screenshot(
                image_path,
                ocr_result,
                run_dir / "annotated.png",
            )
            encoded_png = base64.b64encode(annotated_path.read_bytes()).decode("ascii")
            annotated_image_base64 = f"data:image/png;base64,{encoded_png}"
            stages["bounding_boxes_detection"] = _stage_entry(
                "Completed",
                execution_time_ms=_elapsed_ms(t_annot),
            )
        except (AnnotationServiceError, ImageServiceError, OSError) as exc:
            stages["bounding_boxes_detection"] = _stage_entry(
                "Failed",
                execution_time_ms=_elapsed_ms(t_annot),
                error_message=str(exc),
            )
    else:
        stages["bounding_boxes_detection"] = _stage_entry(
            "Failed",
            execution_time_ms=_elapsed_ms(t_annot),
            error_message="Skipped because OCR extraction did not produce results.",
        )

    # Stages 6-9: Optional Vision LLM Evaluation (only when .env has valid API key + model)
    llm_payload: dict[str, Any] = {
        "usability_score": None,
        "issues": None,
        "recommendations": None,
        "agent_results": None,
        "final_conclusion": None,
    }
    try:
        settings = load_settings()
    except ConfigurationError:
        pending_note = (
            "Pending LLM configuration: set OPENAI_API_KEY and vision-capable "
            "OPENAI_MODEL in .env to run AI evaluation stages."
        )
        for stage_id in (
            "accessibility_analysis",
            "layout_analysis",
            "usability_heuristics",
            "final_validation",
        ):
            stages[stage_id] = _stage_entry("Pending", description=pending_note)
    else:
        llm_payload = _run_llm_evaluation(
            settings=settings,
            image_path=image_path,
            ocr_result=ocr_result,
            color_evidence=color_evidence,
            stages=stages,
        )

    return {
        "analysis_id": run_id,
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "image_metadata": metadata.model_dump(),
        "image_processing": processing_result.model_dump() if processing_result else None,
        "ocr": ocr_result.model_dump() if ocr_result else None,
        "annotated_image_base64": annotated_image_base64,
        "stages": stages,
        "color_evidence": color_evidence,
        **llm_payload,
    }
