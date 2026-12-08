# Usability AI Agent

Agentic AI system for automatic usability evaluation of graphical user interfaces.

> Current status: **Phase 01 (Project Setup)**, **Phase 02 (LLM API Integration)**, **Phase 03 (Image Processing)**, and **Phase 04 (OCR Integration)**.

## Project Structure

```text
usability-ai-agent/
├── app.py                      # Application entry point (Streamlit UI deferred to a later phase)
├── config/
│   ├── settings.py             # Centralized LLM/app environment loading and validation
│   ├── ocr_settings.py         # Tesseract OCR executable, language, and mode settings
│   └── prompts/                # Individual agent System Prompts (7 markdown files)
├── agents/                     # Agent implementations (deferred to later phases)
├── graph/                      # LangGraph orchestration (deferred to later phases)
├── services/
│   ├── llm_service.py          # Centralized LangChain ChatOpenAI service (text, vision, structured output)
│   ├── image_service.py        # Screenshot validation, metadata extraction, and Vision encoding
│   ├── ocr_service.py          # Tesseract OCR extraction (pytesseract.image_to_data) & preprocessing selection
│   ├── annotation_service.py   # Draws bounding boxes & OCR labels onto annotated.png copies
│   └── schemas.py              # Pydantic UsabilityFinding schemas
├── utils/
│   └── image_processing.py     # OpenCV/Pillow image loading, grayscale, resize, crop, OCR prep
├── schemas/
│   ├── image.py                # Pydantic ImageMetadata & ImageProcessingResult schemas
│   └── ocr.py                  # Pydantic BoundingBox, OCRTextElement & OCRResult schemas
├── checks/
│   └── color_analysis.py       # Measured pixel & region RGB color sampling
├── browser/                    # Playwright browser automation (deferred)
├── reports/
│   └── ocr_report.py           # JSON exporter for structured OCR results
├── tests/                      # Environment, unit, image processing, OCR, and live API tests
├── data/
│   ├── examples/               # Place sample UI screenshots here for Vision & OCR integration tests
│   └── processed/              # Saved original/processed/annotated outputs & ocr_result.json
├── .env.example
├── .env
├── .gitignore
├── pyproject.toml
├── uv.lock
└── README.md
```

## Prerequisites

- **Python 3.13** (managed automatically via `uv`)
- **[uv](https://docs.astral.sh/uv/)** package and environment manager
- **Vision-capable LLM API key** (e.g., OpenAI API key with access to a multimodal model such as `gpt-4o` or `gpt-4o-mini`)
- **Tesseract OCR (Windows)** — separate system binary required for later OCR phases (see below)

## Installation & Setup

### 1. Create Environment & Install Dependencies

```powershell
uv python pin 3.13
uv sync
```

### 2. Install Playwright Chromium

```powershell
uv run playwright install chromium
```

### 3. Install Tesseract OCR on Windows (Separate Application)

`pytesseract` is only a Python wrapper; Tesseract OCR itself must be installed separately on Windows:

1. Download the Windows installer from the UB-Mannheim Tesseract releases:
   https://github.com/UB-Mannheim/tesseract/wiki
2. Run the installer (default path is typically `C:\Program Files\Tesseract-OCR\tesseract.exe`).
3. Either add `C:\Program Files\Tesseract-OCR` to your Windows `PATH`, or configure `TESSERACT_CMD` in `.env` (see Configuration below).
4. Verify installation in PowerShell:
   ```powershell
   & "C:\Program Files\Tesseract-OCR\tesseract.exe" --version
   ```

## Configuration

1. Copy `.env.example` to `.env` (if `.env` does not already exist):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Edit `.env` with your credentials, vision-capable model, and Tesseract OCR settings:
   ```dotenv
   OPENAI_API_KEY=sk-...
   OPENAI_MODEL=gpt-4o-mini
   OPENAI_TEMPERATURE=0.0
   TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
   OCR_LANGUAGE=eng
   OCR_OEM=3
   OCR_PSM=3
   ```
   > **Important:** Make sure the selected `OPENAI_MODEL` supports image/vision input. Text-only models will fail the Vision test.

3. Never commit `.env` or expose API keys in source code.

## Running Verification Tests

### Phase 01: Environment & Schema Verification (Offline)

```powershell
uv run pytest tests/test_environment.py tests/test_config_and_schemas.py tests/test_prompts.py -v
```

### Phase 02: Live Text & Vision API Tests

Requires a valid `OPENAI_API_KEY` and vision-capable `OPENAI_MODEL` in `.env` (and a screenshot in `data/examples/` for Vision):

```powershell
uv run python -m tests.test_llm_text
uv run python -m tests.test_llm_vision
```

### Phase 03 & Phase 04: Image Processing, Color Analysis, OCR, Annotation & JSON Export Tests

```powershell
uv run pytest tests/test_image_service.py tests/test_image_processing.py tests/test_ocr_service.py tests/test_annotation.py -v
```

### Run Full Offline-Compatible Pytest Suite

```powershell
uv run pytest -v
```
