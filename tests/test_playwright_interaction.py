"""Phase 09 tests for real Playwright interaction simulation and LangGraph Mode A/B."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterator

import pytest

from agents.accessibility_agent import AccessibilityAgent
from agents.consistency_agent import ConsistencyAgent
from agents.evaluation_agent import EvaluationAgent
from agents.heuristic_agent import HeuristicEvaluationAgent
from agents.perception_agent import PerceptionAgent
from agents.report_agent import ReportAgent
from agents.usability_agent import UsabilityAgent
from browser.interaction_simulator import (
    InteractionSimulator,
    InteractionSimulatorConfig,
    InteractionSimulatorError,
)
from schemas.interaction import InteractionSimulationResult
from tests.test_phase08_workflow import REAL_SAMPLE_SCREENSHOT, _SelectiveFailingStubLLM
from workflows.usability_workflow import build_usability_workflow, run_usability_workflow

_INDEX_HTML = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Sample Usability Target</title></head>
<body>
  <header>
    <nav>
      <a href="/about.html">About Us</a>
      <a href="/missing.html">Broken Help Link</a>
    </nav>
  </header>
  <main>
    <h1>Course Portal</h1>
    <button type="button" id="toggle-btn" onclick="document.getElementById('status-msg').style.display='block';">Show Info</button>
    <button type="button" id="danger-btn">Delete Account</button>
    <div id="status-msg" role="alert" style="display:none;">Information panel opened.</div>
    <form action="/submit" method="post">
      <label for="full_name">Full Name</label>
      <input id="full_name" name="full_name" type="text" required />
      <label for="email">Email</label>
      <input id="email" name="email" type="email" required />
      <label for="password">Password</label>
      <input id="password" name="password" type="password" required />
      <button type="submit">Submit Form</button>
    </form>
  </main>
</body>
</html>
"""

_ABOUT_HTML = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>About Us</title></head>
<body><h1>About Course Portal</h1><a href="/">Home</a></body>
</html>
"""


@pytest.fixture
def local_test_site_url() -> Iterator[str]:
    """Serve a local multi-page HTML site on an ephemeral port for real Chromium tests."""

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path in ("/", "/index.html"):
                body = _INDEX_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/about.html":
                body = _ABOUT_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                body = b"Not Found"
                self.send_response(404)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}/"
    finally:
        server.shutdown()
        server.server_close()


def test_validate_invalid_url_raises() -> None:
    """Non-HTTP(S) URLs must be rejected cleanly."""
    simulator = InteractionSimulator()
    with pytest.raises(InteractionSimulatorError, match="Invalid target URL"):
        simulator.simulate("ftp://example.com/resource")


def test_real_playwright_interaction_simulation(
    local_test_site_url: str, tmp_path: Path
) -> None:
    """Real Playwright Chromium run must detect elements, execute safe checks, and log JSON."""
    simulator = InteractionSimulator(
        InteractionSimulatorConfig(navigation_timeout_ms=8000, action_timeout_ms=3000)
    )
    out_dir = tmp_path / "playwright_run"
    result = simulator.simulate(local_test_site_url, output_dir=out_dir)

    assert isinstance(result, InteractionSimulationResult)
    assert result.page_title == "Sample Usability Target"
    assert len(result.detected_elements) >= 6

    # Verify safety filters skipped destructive button and password input.
    button_steps = [s for s in result.scenarios_executed if s.scenario == "Button Click Testing"]
    assert any(s.target == "Show Info" and s.status == "passed" for s in button_steps)
    assert any(s.target == "Delete Account" and s.status == "skipped" for s in button_steps)

    form_steps = [s for s in result.scenarios_executed if s.scenario == "Form Interaction"]
    assert any("Password" in s.target and s.status == "skipped" for s in form_steps)
    assert any("Full Name" in s.target and s.status == "passed" for s in form_steps)

    # Verify broken link (/missing.html -> 404) was detected and produced a behavioral finding.
    link_steps = [s for s in result.scenarios_executed if s.scenario == "Link Testing"]
    assert any(s.status == "failed" and "404" in s.details for s in link_steps)
    assert any(f.verification_status == "Verified" for f in result.behavioral_findings)

    # Verify screenshots and interaction_log.json were persisted.
    assert len(result.screenshots_captured) >= 2
    for shot in result.screenshots_captured:
        assert Path(shot).exists()
    assert result.log_file_path is not None and Path(result.log_file_path).exists()
    saved_json = json.loads(Path(result.log_file_path).read_text(encoding="utf-8"))
    assert saved_json["target_url"] == local_test_site_url


def test_langgraph_mode_a_vs_mode_b_integration(
    local_test_site_url: str, tmp_path: Path
) -> None:
    """Mode A skips Playwright; Mode B runs Playwright and combines visual + behavioral findings."""
    stub_a = _SelectiveFailingStubLLM()
    compiled_a = build_usability_workflow(
        perception_agent=PerceptionAgent(llm_service=stub_a),  # type: ignore[arg-type]
        usability_agent=UsabilityAgent(llm_service=stub_a),  # type: ignore[arg-type]
        accessibility_agent=AccessibilityAgent(llm_service=stub_a),  # type: ignore[arg-type]
        consistency_agent=ConsistencyAgent(llm_service=stub_a),  # type: ignore[arg-type]
        heuristic_agent=HeuristicEvaluationAgent(llm_service=stub_a),  # type: ignore[arg-type]
        evaluation_agent=EvaluationAgent(llm_service=stub_a),  # type: ignore[arg-type]
        report_agent=ReportAgent(llm_service=stub_a),  # type: ignore[arg-type]
    )
    state_a = run_usability_workflow(
        REAL_SAMPLE_SCREENSHOT, mode="screenshot_only", compiled_graph=compiled_a
    )
    assert state_a["interaction_result"] is None
    assert "playwright_interaction" not in state_a["agent_statuses"]

    stub_b = _SelectiveFailingStubLLM()
    compiled_b = build_usability_workflow(
        perception_agent=PerceptionAgent(llm_service=stub_b),  # type: ignore[arg-type]
        usability_agent=UsabilityAgent(llm_service=stub_b),  # type: ignore[arg-type]
        accessibility_agent=AccessibilityAgent(llm_service=stub_b),  # type: ignore[arg-type]
        consistency_agent=ConsistencyAgent(llm_service=stub_b),  # type: ignore[arg-type]
        heuristic_agent=HeuristicEvaluationAgent(llm_service=stub_b),  # type: ignore[arg-type]
        evaluation_agent=EvaluationAgent(llm_service=stub_b),  # type: ignore[arg-type]
        report_agent=ReportAgent(llm_service=stub_b),  # type: ignore[arg-type]
        interaction_simulator=InteractionSimulator(
            InteractionSimulatorConfig(navigation_timeout_ms=8000, action_timeout_ms=3000)
        ),
    )
    state_b = run_usability_workflow(
        REAL_SAMPLE_SCREENSHOT,
        target_url=local_test_site_url,
        mode="url_and_screenshot",
        interaction_output_dir=tmp_path / "mode_b_interaction",
        compiled_graph=compiled_b,
    )
    assert state_b["interaction_result"] is not None
    assert state_b["agent_statuses"]["playwright_interaction"] == "Completed"
    assert len(state_b["report"].interaction_findings) > 0
    assert len(state_b["evaluation"].validated_issues) > 1
    assert state_b["report"].overall_score == state_b["evaluation"].overall_score
