"""Phase 06: Perception Agent for structured Vision analysis of GUI screenshots."""

from __future__ import annotations

import logging
from pathlib import Path

from pydantic import ValidationError

from agents.prompt_loader import PromptLoadError, load_agent_prompt
from config.settings import ConfigurationError
from schemas.image import ImageMetadata
from schemas.ocr import OCRResult
from schemas.perception import PerceptionOutput
from services.image_service import ImageServiceError, load_image_metadata
from services.llm_service import LLMService, LLMServiceError, get_llm_service

logger = logging.getLogger(__name__)


class PerceptionAgentError(RuntimeError):
    """Raised when the Perception Agent fails to inspect an image or produce valid output."""


class PerceptionAgent:
    """Vision-capable agent that detects visible UI elements and describes layout."""

    def __init__(
        self,
        llm_service: LLMService | None = None,
        system_prompt: str | None = None,
    ) -> None:
        self._llm_service = llm_service
        try:
            self.system_prompt = (
                system_prompt
                if system_prompt is not None
                else load_agent_prompt("perception")
            )
        except PromptLoadError as exc:
            raise PerceptionAgentError(str(exc)) from exc

    def _get_llm(self) -> LLMService:
        """Resolve the shared LLMService instance lazily."""
        if self._llm_service is not None:
            return self._llm_service
        try:
            self._llm_service = get_llm_service()
            return self._llm_service
        except ConfigurationError as exc:
            raise PerceptionAgentError(
                f"LLM configuration is missing or invalid: {exc}"
            ) from exc

    @staticmethod
    def _build_user_prompt(
        metadata: ImageMetadata,
        ocr_result: OCRResult | None = None,
    ) -> str:
        """Build a factual observation request without inventing unseen UI components."""
        lines = [
            "Inspect the attached GUI screenshot and extract a factual structured inventory.",
            f"Image metadata: filename={metadata.filename}, format={metadata.format}, "
            f"dimensions={metadata.width}x{metadata.height}px, channels={metadata.channels}.",
            "Identify visible buttons, inputs, navigation items, images/icons/logos, "
            "text elements, page layout, and visual hierarchy.",
            "Strict rule: report ONLY components and text visibly present in the screenshot. "
            "Never invent hidden or unseen elements.",
        ]
        if ocr_result is not None and ocr_result.elements:
            ocr_snippets = [
                f"{el.text} (conf={el.confidence:.1f}%, box=({el.bounding_box.x},{el.bounding_box.y},{el.bounding_box.width},{el.bounding_box.height}))"
                for el in ocr_result.elements[:60]
            ]
            lines.append(
                "Supplementary OCR detections (verify visually against the screenshot): "
                + "; ".join(ocr_snippets)
            )
        return "\n".join(lines)

    def analyze(
        self,
        image_path: str | Path,
        *,
        ocr_result: OCRResult | None = None,
    ) -> PerceptionOutput:
        """Analyze a screenshot with a Vision-capable LLM and return validated PerceptionOutput."""
        path = Path(image_path)
        logger.info("PerceptionAgent starting analysis for screenshot: %s", path)

        try:
            metadata = load_image_metadata(path)
        except ImageServiceError as exc:
            logger.error("PerceptionAgent rejected invalid screenshot '%s': %s", path, exc)
            raise PerceptionAgentError(f"Invalid screenshot input: {exc}") from exc

        logger.debug(
            "Validated screenshot %s (%dx%d, %s)",
            metadata.filename,
            metadata.width,
            metadata.height,
            metadata.format,
        )

        user_prompt = self._build_user_prompt(metadata, ocr_result=ocr_result)
        llm = self._get_llm()

        try:
            result = llm.analyze_image_structured(
                path,
                user_prompt,
                PerceptionOutput,
                system_prompt=self.system_prompt,
            )
            validated = PerceptionOutput.model_validate(result)
        except (LLMServiceError, ValidationError) as exc:
            logger.error("PerceptionAgent Vision LLM invocation failed: %s", exc)
            raise PerceptionAgentError(f"Perception analysis failed: {exc}") from exc

        logger.info(
            "PerceptionAgent completed for %s: %d buttons, %d inputs, %d navigation, %d images, %d text elements",
            metadata.filename,
            len(validated.buttons),
            len(validated.inputs),
            len(validated.navigation),
            len(validated.images),
            len(validated.text_elements),
        )
        return validated
