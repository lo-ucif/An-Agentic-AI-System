"""Phase 12: Modular JSON and standalone HTML evaluation report generators."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from schemas.evaluation import EvaluationFinding, PrioritizedRecommendation
from schemas.report import JsonEvaluationReport
from schemas.validation import ValidatedEvaluationResult

DEFAULT_REPORTS_OUTPUT_ROOT = (
    Path(__file__).resolve().parent.parent / "reports" / "generated"
)


def _esc(value: Any) -> str:
    """Safely HTML-escape any dynamic text value."""
    return html.escape("" if value is None else str(value), quote=True)


def build_json_evaluation_report(
    *,
    evaluation_id: str,
    validated: ValidatedEvaluationResult,
    workflow_state: dict[str, Any],
    screenshot_info: dict[str, Any] | None = None,
    target_url: str | None = None,
    mode: str = "screenshot_only",
    evaluation_date: str | None = None,
) -> JsonEvaluationReport:
    """Assemble and Pydantic-validate a structured JSON evaluation report."""
    perception = workflow_state.get("perception")
    usability = workflow_state.get("usability")
    accessibility = workflow_state.get("accessibility")
    consistency = workflow_state.get("consistency")
    heuristic = workflow_state.get("heuristic")
    evaluation = workflow_state.get("evaluation")
    report = workflow_state.get("report")
    interaction = workflow_state.get("interaction_result")

    ui_components: dict[str, Any] = {}
    if report is not None and getattr(report, "ui_components", None):
        ui_components = dict(report.ui_components)
    elif perception is not None:
        ui_components = {
            "apparent_domain": perception.apparent_domain,
            "theme_appearance": perception.theme_appearance,
            "layout_description": perception.layout_description,
            "visual_hierarchy": perception.visual_hierarchy,
            "counts": {
                "buttons": len(perception.buttons),
                "inputs": len(perception.inputs),
                "navigation": len(perception.navigation),
                "images": len(perception.images),
                "text_elements": len(perception.text_elements),
            },
            "buttons": [b.model_dump() for b in perception.buttons],
            "inputs": [i.model_dump() for i in perception.inputs],
            "navigation": [n.model_dump() for n in perception.navigation],
            "images": [img.model_dump() for img in perception.images],
            "text_elements": [t.model_dump() for t in perception.text_elements],
        }

    usability_issues = list(usability.findings) if usability else []
    accessibility_issues = list(accessibility.findings) if accessibility else []
    consistency_issues = list(consistency.findings) if consistency else []
    heuristic_findings = list(heuristic.findings) if heuristic else []
    interaction_findings = (
        list(interaction.behavioral_findings)
        if interaction is not None
        else (list(report.interaction_findings) if report is not None else [])
    )

    severity_levels = {
        "critical": sum(1 for i in validated.issues if i.severity == "critical"),
        "high": sum(1 for i in validated.issues if i.severity == "high"),
        "medium": sum(1 for i in validated.issues if i.severity == "medium"),
        "low": sum(1 for i in validated.issues if i.severity == "low"),
        "total": len(validated.issues),
    }

    recommendations: list[PrioritizedRecommendation] = []
    if report is not None and getattr(report, "recommendations", None):
        recommendations = list(report.recommendations)
    elif evaluation is not None:
        recommendations = list(evaluation.recommendations)

    executive_summary = ""
    final_conclusion = ""
    classification = None
    if report is not None:
        executive_summary = report.executive_summary.general_evaluation
        final_conclusion = report.final_conclusion
        classification = report.classification
    elif evaluation is not None:
        executive_summary = evaluation.general_evaluation
        classification = evaluation.classification

    return JsonEvaluationReport(
        evaluation_id=evaluation_id,
        mode=mode,
        target_url=target_url,
        screenshot_info=screenshot_info or {},
        evaluation_date=evaluation_date or datetime.now(timezone.utc).isoformat(),
        overall_score=validated.overall_score,
        classification=classification,
        individual_agent_results=validated.agent_results,
        detected_ui_components=ui_components,
        usability_issues=usability_issues,
        accessibility_issues=accessibility_issues,
        consistency_issues=consistency_issues,
        heuristic_findings=heuristic_findings,
        interaction_findings=interaction_findings,
        severity_levels=severity_levels,
        recommendations=recommendations,
        validation_status=validated.validation_status,
        validation_errors=validated.validation_errors,
        executive_summary=executive_summary or "Evaluation completed.",
        final_conclusion=final_conclusion or "Review validated findings and recommendations.",
    )


def save_json_evaluation_report(
    report: JsonEvaluationReport,
    output_dir: Path | None = None,
) -> Path:
    """Write the validated JSON report into an organized evaluation directory."""
    target_dir = output_dir or (DEFAULT_REPORTS_OUTPUT_ROOT / report.evaluation_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "report.json"
    out_path.write_text(
        json.dumps(report.model_dump(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return out_path


def _render_findings_section(title: str, findings: list[EvaluationFinding]) -> str:
    if not findings:
        return (
            f"<section class='card'><h2>{_esc(title)}</h2>"
            "<p class='muted'>No findings reported in this category.</p></section>"
        )

    cards = []
    for f in findings:
        sev = f.severity.lower()
        cards.append(
            "<article class='finding'>"
            f"<div class='finding-head'><div><span class='mono'>{_esc(f.issue_id)}</span> "
            f"<strong>{_esc(f.title)}</strong></div>"
            f"<span class='badge badge-{_esc(sev)}'>{_esc(f.severity)}</span></div>"
            f"<p>{_esc(f.description)}</p>"
            "<div class='meta-grid'>"
            f"<div><span>Category:</span> {_esc(f.category or 'General')}</div>"
            f"<div><span>Element:</span> {_esc(f.affected_element or 'N/A')}</div>"
            f"<div><span>Confidence:</span> {_esc(f.confidence)} ({_esc(f.verification_status)})</div>"
            "</div>"
            f"<p class='evidence'><strong>Evidence:</strong> {_esc(f.evidence)}</p>"
            f"<p class='rec'><strong>Recommendation:</strong> {_esc(f.recommendation)}</p>"
            "</article>"
        )
    return f"<section class='card'><h2>{_esc(title)}</h2>{''.join(cards)}</section>"


def render_html_evaluation_report(report: JsonEvaluationReport) -> str:
    """Render a standalone, print-friendly, XSS-safe HTML usability evaluation report."""
    score_display = (
        f"{report.overall_score} / 100" if report.overall_score is not None else "N/A"
    )
    counts = report.severity_levels
    total = max(1, counts.get("total", 0))

    agent_rows = []
    for name, res in report.individual_agent_results.items():
        agent_rows.append(
            "<tr>"
            f"<td><strong>{_esc(name.title())}</strong></td>"
            f"<td><span class='badge badge-status-{_esc(res.status)}'>{_esc(res.status)}</span></td>"
            f"<td>{_esc(res.score if res.score is not None else '—')}</td>"
            f"<td>{_esc(res.findings_count)}</td>"
            f"<td>{_esc(res.summary or '—')}</td>"
            "</tr>"
        )

    comp_counts = report.detected_ui_components.get("counts", {})
    comp_rows = "".join(
        f"<tr><td>{_esc(k.replace('_', ' ').title())}</td><td>{_esc(v)}</td></tr>"
        for k, v in comp_counts.items()
    ) or "<tr><td colspan='2' class='muted'>No UI component summary recorded.</td></tr>"

    rec_items = "".join(
        "<div class='rec-item'>"
        f"<div class='finding-head'><strong>{_esc(r.id)}: {_esc(r.title)}</strong>"
        f"<span class='badge badge-{_esc(r.priority.lower())}'>{_esc(r.priority)}</span></div>"
        f"<p>{_esc(r.description)}</p>"
        + (
            f"<p class='muted'>Related issues: {_esc(', '.join(r.related_issue_ids))}</p>"
            if r.related_issue_ids
            else ""
        )
        + "</div>"
        for r in report.recommendations
    ) or "<p class='muted'>No recommendations recorded.</p>"

    severity_bars = "".join(
        "<div class='sev-row'>"
        f"<span class='sev-label'>{_esc(label)}</span>"
        "<div class='sev-track'>"
        f"<div class='sev-fill sev-{_esc(key)}' style='width:{min(100, round((counts.get(key, 0) / total) * 100))}%'></div>"
        "</div>"
        f"<span class='sev-val'>{_esc(counts.get(key, 0))}</span>"
        "</div>"
        for key, label in (
            ("critical", "Critical"),
            ("high", "High"),
            ("medium", "Medium"),
            ("low", "Low"),
        )
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Usability Evaluation Report — {_esc(report.evaluation_id)}</title>
  <style>
    :root {{
      --teal: #0f766e; --teal-soft: #f0fdfa; --bg: #f8fafc; --card: #ffffff;
      --border: #e2e8f0; --text: #0f172a; --muted: #64748b;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.55; padding: 24px; }}
    .container {{ max-width: 1080px; margin: 0 auto; display: flex; flex-direction: column; gap: 20px; }}
    .header {{ background: linear-gradient(135deg, #0f766e, #115e59); color: #fff; border-radius: 16px; padding: 28px; }}
    .header h1 {{ margin: 0 0 6px; font-size: 26px; }}
    .header p {{ margin: 0; opacity: 0.9; font-size: 14px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 22px; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04); }}
    .card h2 {{ margin: 0 0 14px; font-size: 17px; color: var(--teal); border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
    .score-val {{ font-size: 36px; font-weight: 800; color: var(--teal); }}
    .muted {{ color: var(--muted); font-size: 13px; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; color: var(--teal); font-weight: 700; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border); }}
    th {{ background: #f1f5f9; font-weight: 600; color: #334155; }}
    .badge {{ display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 11px; font-weight: 700; text-transform: uppercase; }}
    .badge-critical {{ background: #ffe4e6; color: #9f1239; }}
    .badge-high {{ background: #fee2e2; color: #991b1b; }}
    .badge-medium {{ background: #fef3c7; color: #92400e; }}
    .badge-low {{ background: #ccfbf1; color: #115e59; }}
    .badge-status-completed {{ background: #dcfce7; color: #166534; }}
    .badge-status-failed, .badge-status-malformed {{ background: #fee2e2; color: #991b1b; }}
    .badge-status-missing, .badge-status-pending {{ background: #f1f5f9; color: #475569; }}
    .finding, .rec-item {{ border: 1px solid var(--border); border-radius: 10px; padding: 14px; margin-bottom: 12px; background: #fcfcfd; }}
    .finding-head {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 8px; }}
    .meta-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 8px; font-size: 12px; color: #334155; background: #f8fafc; padding: 8px 10px; border-radius: 8px; margin: 8px 0; }}
    .meta-grid span {{ font-weight: 600; color: var(--muted); }}
    .evidence {{ font-size: 13px; margin: 6px 0; }}
    .rec {{ font-size: 13px; margin: 6px 0 0; background: var(--teal-soft); padding: 8px 10px; border-radius: 8px; color: #134e4a; }}
    .sev-row {{ display: flex; align-items: center; gap: 12px; margin-bottom: 8px; font-size: 13px; }}
    .sev-label {{ width: 70px; font-weight: 600; }}
    .sev-track {{ flex: 1; height: 10px; background: #e2e8f0; border-radius: 999px; overflow: hidden; }}
    .sev-fill {{ height: 100%; }}
    .sev-critical {{ background: #be123c; }} .sev-high {{ background: #dc2626; }} .sev-medium {{ background: #d97706; }} .sev-low {{ background: #0d9488; }}
    .sev-val {{ width: 32px; text-align: right; font-weight: 700; }}
    @media print {{ body {{ background: #fff; padding: 0; }} .card {{ break-inside: avoid; box-shadow: none; }} }}
  </style>
</head>
<body>
  <div class="container">
    <header class="header">
      <h1>Usability Evaluation Report</h1>
      <p>Evaluation ID: {_esc(report.evaluation_id)} &bull; Date: {_esc(report.evaluation_date)} &bull; Mode: {_esc(report.mode)}</p>
    </header>

    <div class="grid">
      <section class="card">
        <h2>Evaluation Information</h2>
        <p><strong>Target URL:</strong> {_esc(report.target_url or 'N/A (Screenshot-only)')}</p>
        <p><strong>Screenshot:</strong> {_esc(report.screenshot_info.get('filename', 'N/A'))} ({_esc(report.screenshot_info.get('width', '?'))} &times; {_esc(report.screenshot_info.get('height', '?'))} px)</p>
        <p><strong>Validation Status:</strong> {_esc(report.validation_status.upper())}</p>
      </section>
      <section class="card">
        <h2>Overall Usability Score</h2>
        <div class="score-val">{_esc(score_display)}</div>
        <p><strong>Classification:</strong> {_esc(report.classification or 'Not available')}</p>
        <p class="muted">Total Validated Issues: {_esc(counts.get('total', 0))}</p>
      </section>
      <section class="card">
        <h2>Severity Distribution</h2>
        {severity_bars}
      </section>
    </div>

    <section class="card">
      <h2>Executive Summary</h2>
      <p>{_esc(report.executive_summary)}</p>
    </section>

    <section class="card">
      <h2>Individual Agent Scores &amp; Status</h2>
      <table>
        <thead><tr><th>Agent</th><th>Status</th><th>Score</th><th>Findings</th><th>Summary</th></tr></thead>
        <tbody>{''.join(agent_rows)}</tbody>
      </table>
    </section>

    <section class="card">
      <h2>Detected UI Components</h2>
      <p><strong>Domain:</strong> {_esc(report.detected_ui_components.get('apparent_domain', 'Unknown'))} &bull; <strong>Theme:</strong> {_esc(report.detected_ui_components.get('theme_appearance', 'unknown'))}</p>
      <p>{_esc(report.detected_ui_components.get('layout_description', ''))}</p>
      <table>
        <thead><tr><th>Component Category</th><th>Count</th></tr></thead>
        <tbody>{comp_rows}</tbody>
      </table>
    </section>

    {_render_findings_section('Usability Findings', report.usability_issues)}
    {_render_findings_section('Accessibility Findings', report.accessibility_issues)}
    {_render_findings_section('Consistency Findings', report.consistency_issues)}
    {_render_findings_section('Heuristic Evaluation', report.heuristic_findings)}
    {(_render_findings_section('Interaction Simulation Findings', report.interaction_findings) if report.interaction_findings else '')}

    <section class="card">
      <h2>Recommendations</h2>
      {rec_items}
    </section>

    <section class="card">
      <h2>Final Conclusion</h2>
      <p>{_esc(report.final_conclusion)}</p>
    </section>
  </div>
</body>
</html>
"""


def save_html_evaluation_report(
    report: JsonEvaluationReport,
    output_dir: Path | None = None,
) -> Path:
    """Save standalone HTML report into an organized evaluation directory."""
    target_dir = output_dir or (DEFAULT_REPORTS_OUTPUT_ROOT / report.evaluation_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "report.html"
    out_path.write_text(render_html_evaluation_report(report), encoding="utf-8")
    return out_path
