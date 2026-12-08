"""Shared base utilities for Phase 07 evaluation, aggregation, and report agents."""

from __future__ import annotations

import json
import logging
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from agents.prompt_loader import PromptLoadError, load_agent_prompt
from config.settings import ConfigurationError
from schemas.evaluation import AgentEvaluationOutput
from schemas.ocr import OCRResult
from schemas.perception import PerceptionOutput
from services.llm_service import LLMService, LLMServiceError, get_llm_service

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class AgentExecutionError(RuntimeError):
    """Raised when an evaluation, aggregation, or report agent fails."""


class BasePromptAgent:
    """Base helper providing centralized prompt loading, LLM access, and error handling."""

    prompt_name: str = ""
    agent_label: str = "Agent"

    def __init__(
        self,
        llm_service: LLMService | None = None,
        system_prompt: str | None = None,
    ) -> None:
        self._llm_service = llm_service
        self._logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        try:
            self.system_prompt = (
                system_prompt
                if system_prompt is not None
                else load_agent_prompt(self.prompt_name)
            )
        except PromptLoadError as exc:
            raise AgentExecutionError(str(exc)) from exc

    def _get_llm(self) -> LLMService:
        """Return configured LLMService instance lazily."""
        if self._llm_service is not None:
            return self._llm_service
        try:
            self._llm_service = get_llm_service()
            return self._llm_service
        except ConfigurationError as exc:
            raise AgentExecutionError(
                f"{self.agent_label} cannot initialize LLM service: {exc}"
            ) from exc

    def _invoke_structured(self, user_prompt: str, schema: type[SchemaT]) -> SchemaT:
        """Invoke the LLM with structured output and validate via Pydantic."""
        llm = self._get_llm()
        try:
            raw_result = llm.send_structured(
                user_prompt,
                schema,
                system_prompt=self.system_prompt,
            )
            return schema.model_validate(raw_result)
        except (LLMServiceError, ValidationError) as exc:
            self._logger.error("%s failed: %s", self.agent_label, exc)
            raise AgentExecutionError(f"{self.agent_label} execution failed: {exc}") from exc


class BaseSpecialistAgent(BasePromptAgent):
    """Shared execution flow for downstream agents evaluating PerceptionOutput."""

    focus_instruction: str = ""

    def _build_context_prompt(
        self,
        perception: PerceptionOutput,
        *,
        ocr_result: OCRResult | None = None,
        interaction_summary: dict[str, Any] | None = None,
        extra_context: str | None = None,
    ) -> str:
        """Serialize PerceptionOutput and optional OCR/interaction context into a clean prompt."""
        sections = [
            f"Analyze the interface inventory below from the perspective of {self.agent_label}.",
            self.focus_instruction,
            "Strict rule: cite ONLY observed elements in PerceptionOutput (and OCR/Playwright context if provided). Never invent unseen components.",
            "PerceptionOutput JSON:\n" + json.dumps(perception.model_dump(), indent=2),
        ]
        if ocr_result is not None:
            ocr_summary = {
                "status": ocr_result.status,
                "original_dimensions": f"{ocr_result.original_width}x{ocr_result.original_height}",
                "detected_elements": len(ocr_result.elements),
                "extracted_text": ocr_result.extracted_text,
            }
            sections.append("OCR Context JSON:\n" + json.dumps(ocr_summary, indent=2))
        if interaction_summary is not None:
            sections.append(
                "Playwright Interaction Context JSON:\n"
                + json.dumps(interaction_summary, indent=2)
            )
        if extra_context:
            sections.append(f"Additional Evaluation Context:\n{extra_context.strip()}")
        return "\n\n".join(part for part in sections if part)

    def evaluate(
        self,
        perception: PerceptionOutput,
        *,
        ocr_result: OCRResult | None = None,
        interaction_summary: dict[str, Any] | None = None,
        extra_context: str | None = None,
    ) -> AgentEvaluationOutput:
        """Evaluate the interface using PerceptionOutput as input context."""
        if not isinstance(perception, PerceptionOutput):
            raise AgentExecutionError(
                f"{self.agent_label} requires a valid PerceptionOutput instance."
            )

        self._logger.info("%s starting evaluation.", self.agent_label)
        prompt = self._build_context_prompt(
            perception,
            ocr_result=ocr_result,
            interaction_summary=interaction_summary,
            extra_context=extra_context,
        )
        output = self._invoke_structured(prompt, AgentEvaluationOutput)
        self._logger.info(
            "%s completed with %d findings.",
            self.agent_label,
            len(output.findings),
        )
        return output
