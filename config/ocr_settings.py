"""Tesseract OCR configuration and Windows binary verification."""

from __future__ import annotations

import os
import shutil
from functools import lru_cache
from pathlib import Path

import pytesseract
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

BASE_DIR = Path(__file__).resolve().parent.parent

_WINDOWS_TESSERACT_CANDIDATES = (
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
)

_INSTALL_HELP = (
    "Tesseract OCR executable was not found. Note that 'pip install pytesseract' "
    "only installs the Python wrapper, not the Tesseract application.\n"
    "Windows setup:\n"
    "1. Install Tesseract OCR from https://github.com/UB-Mannheim/tesseract/wiki\n"
    "2. Set TESSERACT_CMD in your .env file, e.g.:\n"
    r"   TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe"
)


class OCRConfigurationError(RuntimeError):
    """Raised when Tesseract OCR is missing, misconfigured, or cannot execute."""


class OCRSettings(BaseModel):
    """Centralized configuration for Tesseract OCR execution."""

    tesseract_cmd: Path = Field(..., description="Resolved path to the Tesseract executable.")
    language: str = Field(default="eng", min_length=1, description="Tesseract OCR language code(s).")
    oem: int = Field(default=3, ge=0, le=3, description="Tesseract OCR Engine Mode (0-3).")
    psm: int = Field(default=3, ge=0, le=13, description="Tesseract Page Segmentation Mode (0-13).")

    @property
    def tesseract_config_flag(self) -> str:
        """Return CLI flags passed to pytesseract."""
        return f"--oem {self.oem} --psm {self.psm}"


def resolve_tesseract_executable(explicit_path: str | Path | None = None) -> Path:
    """Resolve and validate the Tesseract executable path from env, PATH, or Windows defaults."""
    if explicit_path is not None:
        candidate_str = str(explicit_path).strip()
        if candidate_str:
            candidate = Path(candidate_str)
            if candidate.exists() and candidate.is_file():
                return candidate
            raise OCRConfigurationError(
                f"Configured TESSERACT_CMD path does not exist: '{candidate}'.\n{_INSTALL_HELP}"
            )

    path_binary = shutil.which("tesseract")
    if path_binary:
        return Path(path_binary)

    for default_path in _WINDOWS_TESSERACT_CANDIDATES:
        if default_path.exists() and default_path.is_file():
            return default_path

    raise OCRConfigurationError(_INSTALL_HELP)


def load_ocr_settings(env_file: Path | None = None) -> OCRSettings:
    """Load OCR configuration from environment variables without touching LLM settings."""
    target_env = env_file if env_file is not None else BASE_DIR / ".env"
    if target_env.exists():
        load_dotenv(dotenv_path=target_env, override=False)

    explicit_cmd = os.getenv("TESSERACT_CMD", "").strip() or None
    language = os.getenv("OCR_LANGUAGE", "eng").strip() or "eng"
    raw_oem = os.getenv("OCR_OEM", "3").strip()
    raw_psm = os.getenv("OCR_PSM", "3").strip()

    try:
        oem = int(raw_oem) if raw_oem else 3
    except ValueError as exc:
        raise OCRConfigurationError(f"Invalid OCR_OEM value '{raw_oem}': expected integer 0-3.") from exc

    try:
        psm = int(raw_psm) if raw_psm else 3
    except ValueError as exc:
        raise OCRConfigurationError(f"Invalid OCR_PSM value '{raw_psm}': expected integer 0-13.") from exc

    resolved_cmd = resolve_tesseract_executable(explicit_cmd)

    try:
        return OCRSettings(
            tesseract_cmd=resolved_cmd,
            language=language,
            oem=oem,
            psm=psm,
        )
    except ValidationError as exc:
        raise OCRConfigurationError(f"Invalid OCR configuration: {exc}") from exc


def configure_pytesseract(settings: OCRSettings | None = None) -> OCRSettings:
    """Bind pytesseract to the resolved Tesseract executable and verify it runs."""
    ocr_settings = settings if settings is not None else get_ocr_settings()
    pytesseract.pytesseract.tesseract_cmd = str(ocr_settings.tesseract_cmd)

    try:
        pytesseract.get_tesseract_version()
    except pytesseract.TesseractNotFoundError as exc:
        raise OCRConfigurationError(
            f"Tesseract executable at '{ocr_settings.tesseract_cmd}' could not be launched.\n{_INSTALL_HELP}"
        ) from exc
    except Exception as exc:
        raise OCRConfigurationError(
            f"Failed to verify Tesseract OCR installation at '{ocr_settings.tesseract_cmd}': {exc}"
        ) from exc

    return ocr_settings


@lru_cache(maxsize=1)
def get_ocr_settings() -> OCRSettings:
    """Return cached OCR settings."""
    return load_ocr_settings()


def reset_ocr_settings_cache() -> None:
    """Clear the cached OCR settings (primarily for testing)."""
    get_ocr_settings.cache_clear()
