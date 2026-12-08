"""Phase 01 environment and dependency import verification tests."""

from __future__ import annotations

import importlib
import sys

import pytest

REQUIRED_PACKAGES = [
    "langchain",
    "langgraph",
    "langchain_openai",
    "dotenv",
    "pydantic",
    "cv2",
    "PIL",
    "pytesseract",
    "playwright",
    "streamlit",
    "pytest",
]


def test_python_version_is_3_13() -> None:
    """Verify that the active virtual environment uses Python 3.13."""
    assert sys.version_info[:2] == (3, 13), (
        f"Expected Python 3.13, found {sys.version_info.major}.{sys.version_info.minor}"
    )


@pytest.mark.parametrize("package_name", REQUIRED_PACKAGES)
def test_required_package_importable(package_name: str) -> None:
    """Verify that each required dependency can be imported cleanly."""
    module = importlib.import_module(package_name)
    assert module is not None
