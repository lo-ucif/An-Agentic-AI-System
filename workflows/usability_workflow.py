"""LangGraph multi-agent orchestration workflow for GUI usability evaluation."""

from __future__ import annotations

import logging
import operator
from pathlib import Path
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph

from agents.accessibility_agent import AccessibilityAgent
from agents.base_agent import AgentExecutionError
from agents.consistency_agent import ConsistencyAgent
from agents.evaluation_agent import EvaluationAgent
from agents.heuristic_agent import HeuristicEvaluationAgent
from agents.perception_agent import PerceptionAgent, PerceptionAgentError
from agents.report_agent import ReportAgent
from agents.usability_agent import UsabilityAgent
from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    UsabilityReportOutput,
)
from schemas.ocr import OCRResult
from schemas.perception import PerceptionOutput

logger = logging.getLogger(__name__)


class UsabilityWorkflowError(RuntimeError):
    """Raised when the LangGraph usability evaluation workflow fails."""


class UsabilityWorkflowState(TypedDict, total=False):
    """Shared LangGraph state passed across all seven evaluation agents."""

    image_path: str
    ocr_result: OCRResult | None
    perception: PerceptionOutput
    usability: AgentEvaluationOutput
    accessibility: AgentEvaluationOutput
    consistency: AgentEvaluationOutput
    heuristic: AgentEvaluationOutput
    evaluation: AggregatedEvaluationOutput
    report: UsabilityReportOutput
    errors: Annotated[list[str], operator.add]


def build_usability_workflow(
    *,
    perception_agent: PerceptionAgent | None = None,
    usability_agent: UsabilityAgent | None = None,
    accessibility_agent: AccessibilityAgent | None = None,
    consistency_agent: ConsistencyAgent | None = None,
    heuristic_agent: HeuristicEvaluationAgent | None = None,
    evaluation_agent: EvaluationAgent | None = None,
    report_agent: ReportAgent | None = None,
) -> Any:
    """Compile a LangGraph StateGraph connecting Perception -> 4 Specialists -> Evaluation -> Report."""
    p_agent = perception_agent or PerceptionAgent()
    u_agent = usability_agent or UsabilityAgent()
    a_agent = accessibility_agent or AccessibilityAgent()
    c_agent = consistency_agent or ConsistencyAgent()
    h_agent = heuristic_agent or HeuristicEvaluationAgent()
    e_agent = evaluation_agent or EvaluationAgent()
    r_agent = report_agent or ReportAgent()

    def perception_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        logger.info("Workflow node 'perception' executing.")
        try:
            perception = p_agent.analyze(
                state["image_path"],
                ocr_result=state.get("ocr_result"),
            )
        except PerceptionAgentError as exc:
            raise UsabilityWorkflowError(f"Perception stage failed: {exc}") from exc
        return {"perception": perception}

    def usability_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        logger.info("Workflow node 'usability' executing.")
        output = u_agent.evaluate(
            state["perception"], ocr_result=state.get("ocr_result")
        )
        return {"usability": output}

    def accessibility_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        logger.info("Workflow node 'accessibility' executing.")
        output = a_agent.evaluate(
            state["perception"], ocr_result=state.get("ocr_result")
        )
        return {"accessibility": output}

    def consistency_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        logger.info("Workflow node 'consistency' executing.")
        output = c_agent.evaluate(
            state["perception"], ocr_result=state.get("ocr_result")
        )
        return {"consistency": output}

    def heuristic_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        logger.info("Workflow node 'heuristic' executing.")
        output = h_agent.evaluate(
            state["perception"], ocr_result=state.get("ocr_result")
        )
        return {"heuristic": output}

    def evaluation_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        logger.info("Workflow node 'evaluation' executing.")
        specialist_outputs = [
            state["usability"],
            state["accessibility"],
            state["consistency"],
            state["heuristic"],
        ]
        try:
            evaluation = e_agent.aggregate(state["perception"], specialist_outputs)
        except AgentExecutionError as exc:
            raise UsabilityWorkflowError(f"Evaluation stage failed: {exc}") from exc
        return {"evaluation": evaluation}

    def report_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        logger.info("Workflow node 'report' executing.")
        specialist_outputs = [
            state["usability"],
            state["accessibility"],
            state["consistency"],
            state["heuristic"],
        ]
        try:
            report = r_agent.generate(
                state["perception"],
                specialist_outputs,
                state["evaluation"],
            )
        except AgentExecutionError as exc:
            raise UsabilityWorkflowError(f"Report stage failed: {exc}") from exc
        return {"report": report}

    graph = StateGraph(UsabilityWorkflowState)
    graph.add_node("perception", perception_node)
    graph.add_node("usability", usability_node)
    graph.add_node("accessibility", accessibility_node)
    graph.add_node("consistency", consistency_node)
    graph.add_node("heuristic", heuristic_node)
    graph.add_node("evaluation", evaluation_node)
    graph.add_node("report", report_node)

    graph.add_edge(START, "perception")
    graph.add_edge("perception", "usability")
    graph.add_edge("perception", "accessibility")
    graph.add_edge("perception", "consistency")
    graph.add_edge("perception", "heuristic")
    graph.add_edge(
        ["usability", "accessibility", "consistency", "heuristic"],
        "evaluation",
    )
    graph.add_edge("evaluation", "report")
    graph.add_edge("report", END)

    return graph.compile()


def run_usability_workflow(
    image_path: str | Path,
    *,
    ocr_result: OCRResult | None = None,
    compiled_graph: Any | None = None,
) -> UsabilityWorkflowState:
    """Execute the full 7-agent LangGraph usability evaluation workflow on a screenshot."""
    app = compiled_graph if compiled_graph is not None else build_usability_workflow()
    initial_state: UsabilityWorkflowState = {
        "image_path": str(image_path),
        "ocr_result": ocr_result,
        "errors": [],
    }
    return app.invoke(initial_state)
