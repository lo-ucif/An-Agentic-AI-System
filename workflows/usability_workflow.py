"""Phase 08 & 09: LangGraph multi-agent orchestration supporting Mode A & Mode B."""

from __future__ import annotations

import logging
import operator
from pathlib import Path
from typing import Annotated, Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from agents.accessibility_agent import AccessibilityAgent
from agents.base_agent import AgentExecutionError
from agents.consistency_agent import ConsistencyAgent
from agents.evaluation_agent import EvaluationAgent, compute_usability_score
from agents.heuristic_agent import HeuristicEvaluationAgent
from agents.perception_agent import PerceptionAgent, PerceptionAgentError
from agents.report_agent import ReportAgent
from agents.usability_agent import UsabilityAgent
from browser.interaction_simulator import (
    InteractionSimulator,
    InteractionSimulatorError,
)
from schemas.evaluation import (
    AgentEvaluationOutput,
    AggregatedEvaluationOutput,
    UsabilityReportOutput,
)
from schemas.interaction import InteractionSimulationResult
from schemas.ocr import OCRResult
from schemas.perception import PerceptionOutput

logger = logging.getLogger(__name__)

WorkflowMode = Literal["screenshot_only", "url_and_screenshot"]


def _merge_status_dicts(
    left: dict[str, str], right: dict[str, str]
) -> dict[str, str]:
    """Reducer merging per-node status dictionaries across parallel branches."""
    merged = dict(left)
    merged.update(right)
    return merged


class UsabilityWorkflowError(RuntimeError):
    """Raised when a critical stage of the LangGraph workflow fails."""


class UsabilityWorkflowState(TypedDict, total=False):
    """Shared LangGraph state across Perception, Playwright, Specialists, Evaluation, and Report."""

    mode: WorkflowMode
    image_path: str
    target_url: str | None
    interaction_output_dir: str | None
    ocr_result: OCRResult | None
    perception: PerceptionOutput
    interaction_result: InteractionSimulationResult | None
    usability: AgentEvaluationOutput
    accessibility: AgentEvaluationOutput
    consistency: AgentEvaluationOutput
    heuristic: AgentEvaluationOutput
    evaluation: AggregatedEvaluationOutput
    report: UsabilityReportOutput
    agent_statuses: Annotated[dict[str, str], _merge_status_dicts]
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
    interaction_simulator: InteractionSimulator | None = None,
) -> Any:
    """Compile a LangGraph StateGraph supporting Mode A (screenshot) and Mode B (URL + screenshot)."""
    p_agent = perception_agent or PerceptionAgent()
    u_agent = usability_agent or UsabilityAgent()
    a_agent = accessibility_agent or AccessibilityAgent()
    c_agent = consistency_agent or ConsistencyAgent()
    h_agent = heuristic_agent or HeuristicEvaluationAgent()
    e_agent = evaluation_agent or EvaluationAgent()
    r_agent = report_agent or ReportAgent()
    simulator = interaction_simulator or InteractionSimulator()

    def perception_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        logger.info("Workflow node 'perception' executing.")
        try:
            perception = p_agent.analyze(
                state["image_path"],
                ocr_result=state.get("ocr_result"),
            )
        except PerceptionAgentError as exc:
            logger.error("Workflow node 'perception' failed: %s", exc)
            raise UsabilityWorkflowError(f"Perception stage failed: {exc}") from exc
        return {
            "perception": perception,
            "agent_statuses": {"perception": "Completed"},
        }

    def playwright_interaction_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        target_url = state.get("target_url")
        if not target_url:
            err = "Mode B ('url_and_screenshot') requires a target_url."
            logger.error(err)
            return {
                "interaction_result": None,
                "agent_statuses": {"playwright_interaction": "Failed"},
                "errors": [err],
            }

        logger.info("Workflow node 'playwright_interaction' executing for %s", target_url)
        try:
            result = simulator.simulate(
                target_url,
                output_dir=state.get("interaction_output_dir"),
            )
            node_status = "Failed" if result.status == "failed" else "Completed"
            extra_errors = [result.error_message] if result.error_message else []
            return {
                "interaction_result": result,
                "agent_statuses": {"playwright_interaction": node_status},
                "errors": extra_errors,
            }
        except (InteractionSimulatorError, Exception) as exc:
            err_msg = f"Playwright interaction failed: {exc}"
            logger.warning("Gracefully handling Playwright failure: %s", exc)
            failed_result = InteractionSimulationResult(
                target_url=target_url,
                status="failed",
                summary=err_msg,
                error_message=err_msg,
            )
            return {
                "interaction_result": failed_result,
                "agent_statuses": {"playwright_interaction": "Failed"},
                "errors": [err_msg],
            }

    def _route_after_perception(state: UsabilityWorkflowState) -> str | list[str]:
        mode = state.get("mode", "screenshot_only")
        if mode == "url_and_screenshot" or bool(state.get("target_url")):
            return "playwright_interaction"
        return ["usability", "accessibility", "consistency", "heuristic"]

    def _interaction_summary_dict(
        state: UsabilityWorkflowState,
    ) -> dict[str, Any] | None:
        inter = state.get("interaction_result")
        if inter is None:
            return None
        return {
            "target_url": inter.target_url,
            "status": inter.status,
            "page_title": inter.page_title,
            "final_url": inter.final_url,
            "detected_elements_count": len(inter.detected_elements),
            "scenarios_executed": [s.model_dump() for s in inter.scenarios_executed],
            "console_and_network_errors": [
                e.model_dump() for e in inter.console_and_network_errors
            ],
            "behavioral_findings": [f.model_dump() for f in inter.behavioral_findings],
            "summary": inter.summary,
        }

    def _run_specialist(
        key: str,
        label: str,
        agent: Any,
        state: UsabilityWorkflowState,
    ) -> dict[str, Any]:
        logger.info("Workflow node '%s' executing.", key)
        try:
            output = agent.evaluate(
                state["perception"],
                ocr_result=state.get("ocr_result"),
                interaction_summary=_interaction_summary_dict(state),
            )
            return {
                key: output,
                "agent_statuses": {key: "Completed"},
            }
        except (AgentExecutionError, Exception) as exc:
            err_msg = f"{label} failed: {exc}"
            logger.warning("Gracefully handling failure in node '%s': %s", key, exc)
            fallback = AgentEvaluationOutput(
                agent_name=label,
                summary=err_msg,
                findings=[],
            )
            return {
                key: fallback,
                "agent_statuses": {key: "Failed"},
                "errors": [err_msg],
            }

    def usability_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        return _run_specialist("usability", "Usability Agent", u_agent, state)

    def accessibility_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        return _run_specialist("accessibility", "Accessibility Agent", a_agent, state)

    def consistency_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        return _run_specialist("consistency", "Consistency Agent", c_agent, state)

    def heuristic_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        return _run_specialist(
            "heuristic", "Heuristic Evaluation Agent", h_agent, state
        )

    def evaluation_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        logger.info("Workflow node 'evaluation' executing.")
        statuses = state.get("agent_statuses", {})
        specialist_keys = ("usability", "accessibility", "consistency", "heuristic")
        specialist_outputs = [state[k] for k in specialist_keys if k in state]

        succeeded = [k for k in specialist_keys if statuses.get(k) == "Completed"]
        interaction_res = state.get("interaction_result")
        behavioral_findings = (
            list(interaction_res.behavioral_findings) if interaction_res else []
        )

        if not succeeded and not behavioral_findings:
            raise UsabilityWorkflowError(
                "Evaluation stage failed: all specialist evaluation agents failed."
            )

        try:
            evaluation = e_agent.aggregate(
                state["perception"],
                specialist_outputs,
                interaction_data=_interaction_summary_dict(state),
            )
        except AgentExecutionError as exc:
            raise UsabilityWorkflowError(f"Evaluation stage failed: {exc}") from exc

        # Ensure verified Playwright behavioral findings are combined into validated_issues.
        if behavioral_findings:
            existing_ids = {f.issue_id for f in evaluation.validated_issues}
            existing_titles = {f.title.lower() for f in evaluation.validated_issues}
            combined_issues = list(evaluation.validated_issues)
            added = False
            for bf in behavioral_findings:
                if bf.issue_id not in existing_ids and bf.title.lower() not in existing_titles:
                    combined_issues.append(bf)
                    added = True
            if added:
                score, classification, _ = compute_usability_score(combined_issues)
                evaluation = evaluation.model_copy(
                    update={
                        "validated_issues": combined_issues,
                        "overall_score": score,
                        "classification": classification,
                    }
                )

        return {
            "evaluation": evaluation,
            "agent_statuses": {"evaluation": "Completed"},
        }

    def report_node(state: UsabilityWorkflowState) -> dict[str, Any]:
        logger.info("Workflow node 'report' executing.")
        specialist_outputs = [
            state[k]
            for k in ("usability", "accessibility", "consistency", "heuristic")
            if k in state
        ]
        interaction_res = state.get("interaction_result")
        behavioral_findings = (
            list(interaction_res.behavioral_findings) if interaction_res else []
        )
        try:
            report = r_agent.generate(
                state["perception"],
                specialist_outputs,
                state["evaluation"],
                interaction_findings=behavioral_findings,
                interaction_summary=_interaction_summary_dict(state),
            )
        except AgentExecutionError as exc:
            raise UsabilityWorkflowError(f"Report stage failed: {exc}") from exc

        return {
            "report": report,
            "agent_statuses": {"report": "Completed"},
        }

    graph = StateGraph(UsabilityWorkflowState)
    graph.add_node("perception", perception_node)
    graph.add_node("playwright_interaction", playwright_interaction_node)
    graph.add_node("usability", usability_node)
    graph.add_node("accessibility", accessibility_node)
    graph.add_node("consistency", consistency_node)
    graph.add_node("heuristic", heuristic_node)
    graph.add_node("evaluation", evaluation_node)
    graph.add_node("report", report_node)

    graph.add_edge(START, "perception")
    graph.add_conditional_edges("perception", _route_after_perception)
    graph.add_edge("playwright_interaction", "usability")
    graph.add_edge("playwright_interaction", "accessibility")
    graph.add_edge("playwright_interaction", "consistency")
    graph.add_edge("playwright_interaction", "heuristic")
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
    target_url: str | None = None,
    mode: WorkflowMode | None = None,
    interaction_output_dir: str | Path | None = None,
    ocr_result: OCRResult | None = None,
    compiled_graph: Any | None = None,
) -> UsabilityWorkflowState:
    """Execute the LangGraph workflow in Mode A (screenshot_only) or Mode B (url_and_screenshot)."""
    resolved_mode: WorkflowMode = (
        mode
        if mode is not None
        else ("url_and_screenshot" if target_url else "screenshot_only")
    )
    app = compiled_graph if compiled_graph is not None else build_usability_workflow()
    initial_state: UsabilityWorkflowState = {
        "mode": resolved_mode,
        "image_path": str(image_path),
        "target_url": target_url,
        "interaction_output_dir": str(interaction_output_dir)
        if interaction_output_dir is not None
        else None,
        "ocr_result": ocr_result,
        "interaction_result": None,
        "agent_statuses": {},
        "errors": [],
    }
    return app.invoke(initial_state)
