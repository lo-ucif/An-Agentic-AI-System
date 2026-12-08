"""Phase 09: Safe Playwright browser interaction simulation for real websites."""

from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, sync_playwright
from pydantic import BaseModel, Field

from schemas.evaluation import EvaluationFinding
from schemas.interaction import (
    BrowserConsoleError,
    InteractionSimulationResult,
    InteractionStepResult,
    InteractiveElementInfo,
)

logger = logging.getLogger(__name__)

DEFAULT_INTERACTION_OUTPUT_ROOT = (
    Path(__file__).resolve().parent.parent / "data" / "processed" / "interactions"
)

_DESTRUCTIVE_PATTERN = re.compile(
    r"\b(delete|remove|destroy|erase|purge|pay|purchase|checkout|buy|transfer|"
    r"withdraw|wire|unsubscribe|cancel\s+account|close\s+account|sign\s+out|log\s+out)\b",
    re.IGNORECASE,
)

_SENSITIVE_INPUT_PATTERN = re.compile(
    r"(password|passcode|pin|cvv|cvc|card|credit|iban|ssn|secret|token|otp)",
    re.IGNORECASE,
)


class InteractionSimulatorError(RuntimeError):
    """Raised when Playwright simulator configuration or target URL is invalid."""


class InteractionSimulatorConfig(BaseModel):
    """Configurable timeouts, limits, and browser viewport for safe Playwright runs."""

    headless: bool = True
    navigation_timeout_ms: int = Field(default=15_000, gt=0)
    action_timeout_ms: int = Field(default=5_000, gt=0)
    max_buttons_to_test: int = Field(default=3, ge=0, le=20)
    max_links_to_test: int = Field(default=5, ge=0, le=20)
    max_inputs_to_test: int = Field(default=5, ge=0, le=20)
    viewport_width: int = Field(default=1366, gt=0)
    viewport_height: int = Field(default=768, gt=0)


def validate_target_url(url: str) -> str:
    """Validate that the target URL uses an explicit http or https scheme."""
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise InteractionSimulatorError(
            f"Invalid target URL '{url}'. Must start with http:// or https:// and include a host."
        )
    return cleaned


def _slugify_url(url: str) -> str:
    """Create a filesystem-safe folder name from a target URL."""
    parsed = urlparse(url)
    raw = f"{parsed.netloc}{parsed.path}".strip("/") or "target"
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", raw)[:60]


def _is_destructive_label(text: str) -> bool:
    """Return True if button/link text suggests a destructive or transactional action."""
    return bool(_DESTRUCTIVE_PATTERN.search(text or ""))


def _is_sensitive_input(input_type: str | None, name: str | None, label: str) -> bool:
    """Return True if an input appears sensitive (password, payment, credential, OTP)."""
    if (input_type or "").lower() in {"password", "hidden", "file"}:
        return True
    combined = f"{name or ''} {label}"
    return bool(_SENSITIVE_INPUT_PATTERN.search(combined))


def _discover_interactive_elements(page: Page) -> list[InteractiveElementInfo]:
    """Inspect the live DOM dynamically to catalog buttons, links, inputs, and forms."""
    raw_items: list[dict[str, Any]] = page.evaluate(
        """() => {
          const results = [];
          const isVisible = (el) => {
            const style = window.getComputedStyle(el);
            const rect = el.getBoundingClientRect();
            return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
          };

          const buildSelector = (el, fallbackIdx, prefix) => {
            if (el.id) return `#${CSS.escape(el.id)}`;
            if (el.getAttribute('name')) return `${el.tagName.toLowerCase()}[name="${el.getAttribute('name')}"]`;
            return `${prefix}[data-pw-idx="${fallbackIdx}"]`;
          };

          document.querySelectorAll('button, [role="button"], input[type="button"], input[type="submit"]').forEach((el, idx) => {
            const text = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim();
            results.push({
              element_type: 'button',
              tag: el.tagName.toLowerCase(),
              text,
              selector: el.id ? `#${el.id}` : `button:nth-of-type(${idx + 1})`,
              input_type: el.getAttribute('type'),
              name: el.getAttribute('name'),
              href: null,
              required: false,
              disabled: Boolean(el.disabled || el.getAttribute('aria-disabled') === 'true'),
              visible: isVisible(el),
            });
          });

          document.querySelectorAll('a[href]').forEach((el, idx) => {
            const text = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || '').trim();
            results.push({
              element_type: 'link',
              tag: 'a',
              text,
              selector: el.id ? `#${el.id}` : `a[href]:nth-of-type(${idx + 1})`,
              input_type: null,
              name: null,
              href: el.getAttribute('href'),
              required: false,
              disabled: false,
              visible: isVisible(el),
            });
          });

          document.querySelectorAll('input, textarea, select').forEach((el, idx) => {
            const tag = el.tagName.toLowerCase();
            const typeAttr = (el.getAttribute('type') || (tag === 'input' ? 'text' : tag)).toLowerCase();
            if (['button', 'submit', 'reset', 'hidden'].includes(typeAttr)) return;
            const elemType = tag === 'textarea' ? 'textarea' : tag === 'select' ? 'select' : 'input';
            const labelEl = el.id ? document.querySelector(`label[for="${el.id}"]`) : null;
            const text = (
              (labelEl && labelEl.innerText) ||
              el.getAttribute('aria-label') ||
              el.getAttribute('placeholder') ||
              el.getAttribute('name') ||
              ''
            ).trim();
            results.push({
              element_type: elemType,
              tag,
              text,
              selector: el.id
                ? `#${el.id}`
                : el.getAttribute('name')
                  ? `${tag}[name="${el.getAttribute('name')}"]`
                  : `${tag}:nth-of-type(${idx + 1})`,
              input_type: typeAttr,
              name: el.getAttribute('name'),
              href: null,
              required: Boolean(el.required || el.getAttribute('aria-required') === 'true'),
              disabled: Boolean(el.disabled),
              visible: isVisible(el),
            });
          });

          document.querySelectorAll('form').forEach((el, idx) => {
            results.push({
              element_type: 'form',
              tag: 'form',
              text: el.getAttribute('aria-label') || el.getAttribute('id') || `form-${idx + 1}`,
              selector: el.id ? `#${el.id}` : `form:nth-of-type(${idx + 1})`,
              input_type: null,
              name: el.getAttribute('name'),
              href: el.getAttribute('action'),
              required: false,
              disabled: false,
              visible: isVisible(el),
            });
          });

          return results;
        }"""
    )
    return [InteractiveElementInfo.model_validate(item) for item in raw_items]


def _collect_visible_error_messages(page: Page) -> list[str]:
    """Scan the live DOM for visible alert, validation, or error messages."""
    messages: list[str] = page.evaluate(
        """() => {
          const selectors = [
            '[role="alert"]',
            '.error',
            '.error-message',
            '.invalid-feedback',
            '.alert-danger',
            '[aria-invalid="true"]',
          ];
          const found = new Set();
          selectors.forEach((sel) => {
            document.querySelectorAll(sel).forEach((el) => {
              const style = window.getComputedStyle(el);
              const rect = el.getBoundingClientRect();
              if (style.display === 'none' || style.visibility === 'hidden' || rect.width === 0) return;
              const txt = (el.innerText || el.getAttribute('aria-errormessage') || '').trim();
              if (txt) found.add(txt);
            });
          });
          return Array.from(found);
        }"""
    )
    return [m for m in messages if m.strip()]


class InteractionSimulator:
    """Executes safe Playwright Chromium interaction scenarios on a target URL."""

    def __init__(self, config: InteractionSimulatorConfig | None = None) -> None:
        self.config = config or InteractionSimulatorConfig()

    def simulate(
        self,
        target_url: str,
        *,
        output_dir: str | Path | None = None,
    ) -> InteractionSimulationResult:
        """Open target_url in Chromium, run safe interaction checks, and return JSON result."""
        validated_url = validate_target_url(target_url)
        target_dir = (
            Path(output_dir)
            if output_dir is not None
            else DEFAULT_INTERACTION_OUTPUT_ROOT / _slugify_url(validated_url)
        )
        target_dir.mkdir(parents=True, exist_ok=True)

        logs: list[str] = []
        captured_errors: list[BrowserConsoleError] = []
        screenshots: list[str] = []
        scenarios: list[InteractionStepResult] = []
        detected_elements: list[InteractiveElementInfo] = []
        page_title = ""
        final_url = validated_url

        def log_event(message: str) -> None:
            logger.info("[Playwright] %s", message)
            logs.append(message)

        log_event(f"Starting interaction simulation for {validated_url}")

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=self.config.headless)
                context = browser.new_context(
                    viewport={
                        "width": self.config.viewport_width,
                        "height": self.config.viewport_height,
                    }
                )
                page = context.new_page()
                page.set_default_navigation_timeout(self.config.navigation_timeout_ms)
                page.set_default_timeout(self.config.action_timeout_ms)

                page.on(
                    "console",
                    lambda msg: captured_errors.append(
                        BrowserConsoleError(
                            source="console",
                            message=msg.text,
                            url=page.url,
                        )
                    )
                    if msg.type == "error"
                    else None,
                )
                page.on(
                    "pageerror",
                    lambda exc: captured_errors.append(
                        BrowserConsoleError(
                            source="pageerror",
                            message=str(exc),
                            url=page.url,
                        )
                    ),
                )
                page.on(
                    "requestfailed",
                    lambda req: captured_errors.append(
                        BrowserConsoleError(
                            source="requestfailed",
                            message=req.failure or "Request failed",
                            url=req.url,
                        )
                    ),
                )
                page.on(
                    "response",
                    lambda resp: captured_errors.append(
                        BrowserConsoleError(
                            source="http_error",
                            message=f"HTTP {resp.status} {resp.status_text}".strip(),
                            url=resp.url,
                            status_code=resp.status,
                        )
                    )
                    if resp.status >= 400
                    else None,
                )

                response = page.goto(validated_url, wait_until="domcontentloaded")
                page.wait_for_timeout(200)
                page_title = page.title()
                final_url = page.url
                status_code = response.status if response else None
                log_event(
                    f"Opened page '{page_title}' at {final_url} (HTTP {status_code})"
                )

                initial_shot = target_dir / "initial_page.png"
                page.screenshot(path=str(initial_shot), full_page=True)
                screenshots.append(str(initial_shot))

                detected_elements = _discover_interactive_elements(page)
                log_event(f"Discovered {len(detected_elements)} interactive DOM elements.")

                # 1. Button Click Testing
                self._run_button_click_testing(
                    page,
                    validated_url,
                    detected_elements,
                    scenarios,
                    screenshots,
                    target_dir,
                    log_event,
                )

                # 2. Form Interaction
                self._run_form_interaction(
                    page,
                    detected_elements,
                    scenarios,
                    screenshots,
                    target_dir,
                    log_event,
                )

                # 3. Input Validation
                self._run_input_validation(
                    page,
                    detected_elements,
                    scenarios,
                    log_event,
                )

                # 4. Navigation Testing
                self._run_navigation_testing(
                    page,
                    validated_url,
                    detected_elements,
                    scenarios,
                    screenshots,
                    target_dir,
                    log_event,
                )

                # 5. Link Testing
                self._run_link_testing(
                    page,
                    validated_url,
                    detected_elements,
                    scenarios,
                    log_event,
                )

                # 6. Error Message Detection
                self._run_error_message_detection(page, scenarios, log_event)

                context.close()
                browser.close()

        except PlaywrightError as exc:
            err_text = f"Playwright browser error: {exc}"
            log_event(err_text)
            findings = self._derive_behavioral_findings(
                scenarios, captured_errors, fatal_error=err_text
            )
            result = InteractionSimulationResult(
                target_url=validated_url,
                status="failed",
                page_title=page_title,
                final_url=final_url,
                detected_elements=detected_elements,
                scenarios_executed=scenarios,
                console_and_network_errors=captured_errors,
                screenshots_captured=screenshots,
                interaction_logs=logs,
                behavioral_findings=findings,
                summary=f"Browser simulation failed while accessing {validated_url}.",
                error_message=err_text,
            )
            log_path = self._save_interaction_log(result, target_dir)
            return result.model_copy(update={"log_file_path": str(log_path)})

        findings = self._derive_behavioral_findings(scenarios, captured_errors)
        has_failures = any(s.status in {"failed", "error"} for s in scenarios)
        sim_status = "partial" if (has_failures or captured_errors) else "success"
        summary = (
            f"Simulated {len(scenarios)} checks across {len(detected_elements)} detected "
            f"elements on {validated_url}; captured {len(captured_errors)} browser/HTTP errors "
            f"and {len(findings)} behavioral findings."
        )

        result = InteractionSimulationResult(
            target_url=validated_url,
            status=sim_status,
            page_title=page_title,
            final_url=final_url,
            detected_elements=detected_elements,
            scenarios_executed=scenarios,
            console_and_network_errors=captured_errors,
            screenshots_captured=screenshots,
            interaction_logs=logs,
            behavioral_findings=findings,
            summary=summary,
        )
        log_path = self._save_interaction_log(result, target_dir)
        return result.model_copy(update={"log_file_path": str(log_path)})

    def _run_button_click_testing(
        self,
        page: Page,
        base_url: str,
        elements: list[InteractiveElementInfo],
        scenarios: list[InteractionStepResult],
        screenshots: list[str],
        target_dir: Path,
        log_event: Any,
    ) -> None:
        """Safely test visible non-destructive, non-submit buttons."""
        buttons = [e for e in elements if e.element_type == "button" and e.visible]
        if not buttons:
            scenarios.append(
                InteractionStepResult(
                    scenario="Button Click Testing",
                    target="page",
                    action="Scan visible buttons",
                    status="skipped",
                    details="No visible buttons found on page.",
                    observed_url=page.url,
                )
            )
            return

        tested = 0
        for btn in buttons:
            if tested >= self.config.max_buttons_to_test:
                break
            label = btn.text or btn.selector
            if btn.disabled:
                scenarios.append(
                    InteractionStepResult(
                        scenario="Button Click Testing",
                        target=label,
                        action="Inspect disabled button",
                        status="skipped",
                        details=f"Button '{label}' is disabled.",
                        observed_url=page.url,
                    )
                )
                continue
            if _is_destructive_label(label) or (btn.input_type or "").lower() == "submit":
                scenarios.append(
                    InteractionStepResult(
                        scenario="Button Click Testing",
                        target=label,
                        action="Safety check before click",
                        status="skipped",
                        details=f"Skipped '{label}' to avoid submitting forms or destructive actions.",
                        observed_url=page.url,
                    )
                )
                continue

            start = time.perf_counter()
            try:
                locator = (
                    page.get_by_role("button", name=btn.text, exact=True).first
                    if btn.text
                    else page.locator(btn.selector).first
                )
                before_html_len = len(page.content())
                before_url = page.url
                locator.click(timeout=self.config.action_timeout_ms)
                page.wait_for_timeout(150)
                after_url = page.url
                after_html_len = len(page.content())
                visible_errors = _collect_visible_error_messages(page)

                shot_path = target_dir / f"after_button_{tested + 1}.png"
                page.screenshot(path=str(shot_path))
                screenshots.append(str(shot_path))

                dom_changed = after_html_len != before_html_len or after_url != before_url
                detail_msg = (
                    f"Clicked '{label}' safely; URL={after_url}, DOM changed={dom_changed}."
                )
                scenarios.append(
                    InteractionStepResult(
                        scenario="Button Click Testing",
                        target=label,
                        action="Click non-destructive button",
                        status="passed",
                        details=detail_msg,
                        observed_url=after_url,
                        error_messages=visible_errors,
                        screenshot_path=str(shot_path),
                        duration_ms=(time.perf_counter() - start) * 1000.0,
                    )
                )
                log_event(detail_msg)
                tested += 1
                if page.url != base_url:
                    page.goto(base_url, wait_until="domcontentloaded")
            except PlaywrightError as exc:
                scenarios.append(
                    InteractionStepResult(
                        scenario="Button Click Testing",
                        target=label,
                        action="Click non-destructive button",
                        status="error",
                        details=f"Click failed on '{label}': {exc}",
                        observed_url=page.url,
                        duration_ms=(time.perf_counter() - start) * 1000.0,
                    )
                )

    def _run_form_interaction(
        self,
        page: Page,
        elements: list[InteractiveElementInfo],
        scenarios: list[InteractionStepResult],
        screenshots: list[str],
        target_dir: Path,
        log_event: Any,
    ) -> None:
        """Safely populate non-sensitive visible text/email/search inputs without submitting."""
        inputs = [
            e
            for e in elements
            if e.element_type in {"input", "textarea"} and e.visible and not e.disabled
        ]
        if not inputs:
            scenarios.append(
                InteractionStepResult(
                    scenario="Form Interaction",
                    target="form_inputs",
                    action="Scan form inputs",
                    status="skipped",
                    details="No editable visible text inputs found.",
                    observed_url=page.url,
                )
            )
            return

        filled_count = 0
        for inp in inputs:
            if filled_count >= self.config.max_inputs_to_test:
                break
            label = inp.text or inp.name or inp.selector
            if _is_sensitive_input(inp.input_type, inp.name, label):
                scenarios.append(
                    InteractionStepResult(
                        scenario="Form Interaction",
                        target=label,
                        action="Sensitivity filter",
                        status="skipped",
                        details=f"Skipped sensitive input '{label}' ({inp.input_type}).",
                        observed_url=page.url,
                    )
                )
                continue

            if (inp.input_type or "text") not in {"text", "email", "search", "url", "tel", "textarea"}:
                continue

            sample_val = (
                "test.user@example.com"
                if inp.input_type == "email"
                else "Sample Test Input"
            )
            start = time.perf_counter()
            try:
                locator = page.locator(inp.selector).first
                locator.fill(sample_val, timeout=self.config.action_timeout_ms)
                actual_val = locator.input_value(timeout=self.config.action_timeout_ms)
                passed = actual_val == sample_val
                scenarios.append(
                    InteractionStepResult(
                        scenario="Form Interaction",
                        target=label,
                        action=f"Fill synthetic value into {inp.input_type}",
                        status="passed" if passed else "failed",
                        details=(
                            f"Input '{label}' accepted synthetic text safely (no form submission)."
                            if passed
                            else f"Input '{label}' value mismatch after fill."
                        ),
                        observed_url=page.url,
                        duration_ms=(time.perf_counter() - start) * 1000.0,
                    )
                )
                filled_count += 1
            except PlaywrightError as exc:
                scenarios.append(
                    InteractionStepResult(
                        scenario="Form Interaction",
                        target=label,
                        action="Fill synthetic value",
                        status="error",
                        details=f"Could not interact with input '{label}': {exc}",
                        observed_url=page.url,
                        duration_ms=(time.perf_counter() - start) * 1000.0,
                    )
                )

        if filled_count > 0:
            shot_path = target_dir / "after_form_fill.png"
            page.screenshot(path=str(shot_path))
            screenshots.append(str(shot_path))
            log_event(f"Filled {filled_count} non-sensitive inputs safely.")

    def _run_input_validation(
        self,
        page: Page,
        elements: list[InteractiveElementInfo],
        scenarios: list[InteractionStepResult],
        log_event: Any,
    ) -> None:
        """Check native/inline validation behavior on non-sensitive inputs with invalid samples."""
        candidates = [
            e
            for e in elements
            if e.element_type in {"input", "textarea"}
            and e.visible
            and not e.disabled
            and not _is_sensitive_input(e.input_type, e.name, e.text)
            and (e.required or e.input_type == "email")
        ]
        if not candidates:
            scenarios.append(
                InteractionStepResult(
                    scenario="Input Validation",
                    target="form_validation",
                    action="Inspect validation constraints",
                    status="skipped",
                    details="No non-sensitive required or email inputs detected for validation probing.",
                    observed_url=page.url,
                )
            )
            return

        for inp in candidates[: self.config.max_inputs_to_test]:
            label = inp.text or inp.name or inp.selector
            start = time.perf_counter()
            try:
                locator = page.locator(inp.selector).first
                invalid_value = "invalid-email-format" if inp.input_type == "email" else ""
                locator.fill(invalid_value, timeout=self.config.action_timeout_ms)
                locator.blur()
                page.wait_for_timeout(100)

                validity: dict[str, Any] = locator.evaluate(
                    """(el) => ({
                      valid: el.checkValidity ? el.checkValidity() : true,
                      message: el.validationMessage || ''
                    })"""
                )
                visible_errors = _collect_visible_error_messages(page)
                has_feedback = (not validity["valid"]) or bool(visible_errors)

                scenarios.append(
                    InteractionStepResult(
                        scenario="Input Validation",
                        target=label,
                        action="Test invalid/empty constraint check",
                        status="passed" if has_feedback else "failed",
                        details=(
                            f"Validation feedback triggered for '{label}': "
                            f"{validity['message'] or '; '.join(visible_errors)}"
                            if has_feedback
                            else f"Required/email input '{label}' showed no validation error on invalid input."
                        ),
                        observed_url=page.url,
                        error_messages=visible_errors
                        or ([validity["message"]] if validity["message"] else []),
                        duration_ms=(time.perf_counter() - start) * 1000.0,
                    )
                )
                log_event(f"Checked input validation for '{label}' (feedback={has_feedback}).")
            except PlaywrightError as exc:
                scenarios.append(
                    InteractionStepResult(
                        scenario="Input Validation",
                        target=label,
                        action="Test invalid/empty constraint check",
                        status="error",
                        details=f"Input validation check failed on '{label}': {exc}",
                        observed_url=page.url,
                        duration_ms=(time.perf_counter() - start) * 1000.0,
                    )
                )

    def _run_navigation_testing(
        self,
        page: Page,
        base_url: str,
        elements: list[InteractiveElementInfo],
        scenarios: list[InteractionStepResult],
        screenshots: list[str],
        target_dir: Path,
        log_event: Any,
    ) -> None:
        """Navigate safely to same-origin links and verify back navigation."""
        base_host = urlparse(base_url).netloc
        nav_links = [
            e
            for e in elements
            if e.element_type == "link"
            and e.visible
            and e.href
            and not e.href.startswith(("#", "mailto:", "tel:", "javascript:"))
            and not _is_destructive_label(e.text)
            and urlparse(urljoin(base_url, e.href)).netloc == base_host
        ]
        if not nav_links:
            scenarios.append(
                InteractionStepResult(
                    scenario="Navigation Testing",
                    target="navigation",
                    action="Scan same-origin navigation links",
                    status="skipped",
                    details="No navigable same-origin links found.",
                    observed_url=page.url,
                )
            )
            return

        target_link = nav_links[0]
        resolved_href = urljoin(base_url, target_link.href or "")
        label = target_link.text or resolved_href
        start = time.perf_counter()

        try:
            resp = page.goto(resolved_href, wait_until="domcontentloaded")
            page.wait_for_timeout(150)
            status_code = resp.status if resp else 200
            shot_path = target_dir / "after_navigation.png"
            page.screenshot(path=str(shot_path))
            screenshots.append(str(shot_path))

            nav_ok = status_code < 400
            page.go_back(wait_until="domcontentloaded")
            scenarios.append(
                InteractionStepResult(
                    scenario="Navigation Testing",
                    target=label,
                    action=f"Navigate to {resolved_href} and go back",
                    status="passed" if nav_ok else "failed",
                    details=f"Navigated to '{resolved_href}' (HTTP {status_code}) and returned.",
                    observed_url=resolved_href,
                    screenshot_path=str(shot_path),
                    duration_ms=(time.perf_counter() - start) * 1000.0,
                )
            )
            log_event(f"Navigation test to {resolved_href} finished (HTTP {status_code}).")
        except PlaywrightError as exc:
            scenarios.append(
                InteractionStepResult(
                    scenario="Navigation Testing",
                    target=label,
                    action=f"Navigate to {resolved_href}",
                    status="error",
                    details=f"Navigation error on '{resolved_href}': {exc}",
                    observed_url=page.url,
                    duration_ms=(time.perf_counter() - start) * 1000.0,
                )
            )
            try:
                page.goto(base_url, wait_until="domcontentloaded")
            except PlaywrightError:
                pass

    def _run_link_testing(
        self,
        page: Page,
        base_url: str,
        elements: list[InteractiveElementInfo],
        scenarios: list[InteractionStepResult],
        log_event: Any,
    ) -> None:
        """Check same-origin href targets via Playwright APIRequestContext to catch broken links."""
        base_host = urlparse(base_url).netloc
        links = [
            e
            for e in elements
            if e.element_type == "link"
            and e.href
            and not e.href.startswith(("#", "mailto:", "tel:", "javascript:"))
            and urlparse(urljoin(base_url, e.href)).netloc == base_host
        ]
        if not links:
            scenarios.append(
                InteractionStepResult(
                    scenario="Link Testing",
                    target="links",
                    action="Inspect link targets",
                    status="skipped",
                    details="No same-origin HTTP links found to verify.",
                    observed_url=page.url,
                )
            )
            return

        seen_urls: set[str] = set()
        for link in links:
            if len(seen_urls) >= self.config.max_links_to_test:
                break
            resolved = urljoin(base_url, link.href or "")
            if resolved in seen_urls:
                continue
            seen_urls.add(resolved)

            start = time.perf_counter()
            label = link.text or resolved
            try:
                resp = page.context.request.get(
                    resolved, timeout=self.config.action_timeout_ms
                )
                ok = resp.status < 400
                scenarios.append(
                    InteractionStepResult(
                        scenario="Link Testing",
                        target=label,
                        action=f"GET {resolved}",
                        status="passed" if ok else "failed",
                        details=f"Link '{label}' responded with HTTP {resp.status}.",
                        observed_url=resolved,
                        duration_ms=(time.perf_counter() - start) * 1000.0,
                    )
                )
                log_event(f"Link check {resolved} -> HTTP {resp.status}")
            except PlaywrightError as exc:
                scenarios.append(
                    InteractionStepResult(
                        scenario="Link Testing",
                        target=label,
                        action=f"GET {resolved}",
                        status="error",
                        details=f"Link request failed for '{resolved}': {exc}",
                        observed_url=resolved,
                        duration_ms=(time.perf_counter() - start) * 1000.0,
                    )
                )

    def _run_error_message_detection(
        self,
        page: Page,
        scenarios: list[InteractionStepResult],
        log_event: Any,
    ) -> None:
        """Record any visible alert or inline error messages present in the live DOM."""
        start = time.perf_counter()
        visible_errors = _collect_visible_error_messages(page)
        scenarios.append(
            InteractionStepResult(
                scenario="Error Message Detection",
                target="dom_alerts",
                action="Scan visible error/alert elements",
                status="passed",
                details=(
                    f"Detected {len(visible_errors)} visible error/alert messages."
                    if visible_errors
                    else "No visible UI error banners or alert messages detected."
                ),
                observed_url=page.url,
                error_messages=visible_errors,
                duration_ms=(time.perf_counter() - start) * 1000.0,
            )
        )
        log_event(f"Error message scan found {len(visible_errors)} visible alert(s).")

    @staticmethod
    def _derive_behavioral_findings(
        scenarios: list[InteractionStepResult],
        console_errors: list[BrowserConsoleError],
        *,
        fatal_error: str | None = None,
    ) -> list[EvaluationFinding]:
        """Convert real Playwright failures and browser errors into EvaluationFinding items."""
        findings: list[EvaluationFinding] = []
        counter = 1

        if fatal_error:
            findings.append(
                EvaluationFinding(
                    issue_id=f"INT-{counter:03d}",
                    title="Target page failed to load or respond in Chromium",
                    description="Playwright could not complete loading the target website.",
                    evidence=f"Playwright execution error: {fatal_error}",
                    severity="Critical",
                    recommendation="Verify server availability, URL reachability, and initial page load performance.",
                    confidence="High",
                    verification_status="Verified",
                    category="Interaction / Availability",
                    affected_element="Target URL",
                )
            )
            counter += 1

        for step in scenarios:
            if step.status in {"failed", "error"}:
                severity = (
                    "High"
                    if step.scenario in {"Navigation Testing", "Link Testing", "Button Click Testing"}
                    else "Medium"
                )
                findings.append(
                    EvaluationFinding(
                        issue_id=f"INT-{counter:03d}",
                        title=f"{step.scenario} failure on '{step.target}'",
                        description=step.details,
                        evidence=f"Playwright {step.scenario} ({step.action}) at {step.observed_url}: {step.details}",
                        severity=severity,
                        recommendation="Fix the broken route/handler or ensure clear validation feedback is displayed to users.",
                        confidence="High",
                        verification_status="Verified",
                        category=f"Interaction / {step.scenario}",
                        affected_element=step.target,
                    )
                )
                counter += 1

        if console_errors:
            sample = "; ".join(
                f"[{err.source}] {err.message}" for err in console_errors[:3]
            )
            findings.append(
                EvaluationFinding(
                    issue_id=f"INT-{counter:03d}",
                    title="Browser console or HTTP errors detected during interaction",
                    description=f"Captured {len(console_errors)} browser/network error(s) during live Playwright execution.",
                    evidence=f"Playwright runtime error capture: {sample}",
                    severity="High"
                    if any(e.source in {"pageerror", "http_error"} for e in console_errors)
                    else "Medium",
                    recommendation="Resolve failing HTTP endpoints and unhandled JavaScript runtime exceptions.",
                    confidence="High",
                    verification_status="Verified",
                    category="Interaction / Runtime Stability",
                    affected_element="Browser Runtime",
                )
            )

        return findings

    @staticmethod
    def _save_interaction_log(
        result: InteractionSimulationResult, target_dir: Path
    ) -> Path:
        """Persist structured interaction results as JSON without modifying external inputs."""
        log_path = target_dir / "interaction_log.json"
        log_path.write_text(
            json.dumps(result.model_dump(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return log_path
