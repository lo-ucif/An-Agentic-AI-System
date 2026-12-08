"""Prompt loading utilities keeping agent system prompts separate from logic."""

from __future__ import annotations

from pathlib import Path

AGENTS_PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


class PromptLoadError(FileNotFoundError):
    """Raised when an expected agent prompt file cannot be found or is empty."""


def load_agent_prompt(prompt_name: str, prompts_dir: Path | None = None) -> str:
    """Load an agent system prompt markdown file from ``agents/prompts/``."""
    base_dir = prompts_dir if prompts_dir is not None else AGENTS_PROMPTS_DIR
    filename = prompt_name if prompt_name.endswith(".md") else f"{prompt_name}.md"
    prompt_path = base_dir / filename

    if not prompt_path.exists() or not prompt_path.is_file():
        raise PromptLoadError(f"Agent system prompt file not found: {prompt_path}")

    content = prompt_path.read_text(encoding="utf-8").strip()
    if not content:
        raise PromptLoadError(f"Agent system prompt file is empty: {prompt_path}")

    return content
