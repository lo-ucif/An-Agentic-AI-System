# Usability AI Agent

Agentic AI system for automatic usability evaluation of graphical user interfaces.

> Current status: **Phases 01–09 implemented** (Setup, LLM API, Image Processing, OCR, System Prompts, 7 Specialized Agents, LangGraph Orchestration, Playwright Interaction Simulation, and React Frontend Dashboard).

## Project Structure

```text
usability-ai-agent/
├── app.py                      # ASGI HTTP server exposing / and /api/analyze
├── config/
│   ├── settings.py             # Centralized LLM/app environment loading and validation
│   ├── ocr_settings.py         # Tesseract OCR executable, language, and mode settings
│   └── prompts/                # Initial HCI curriculum prompt files
├── agents/
│   ├── prompts/                # Phase 05 specialized System Prompts (7 markdown files)
│   ├── prompt_loader.py        # Loads markdown prompts cleanly
│   ├── base_agent.py           # Shared structured LLM invocation & error handling
│   ├── perception_agent.py     # Vision-based UI component & layout extractor
│   ├── usability_agent.py      # Task flow, learnability & workload evaluator
│   ├── accessibility_agent.py  # Contrast, readability & inclusive barrier evaluator
│   ├── consistency_agent.py    # Visual & lexical consistency evaluator
│   ├── heuristic_agent.py      # Nielsen's 10 Usability Heuristics evaluator
│   ├── evaluation_agent.py     # Cross-agent aggregation, dedup & explicit scoring
│   └── report_agent.py         # Final 9-section structured & Markdown report generator
├── workflows/
│   └── usability_workflow.py   # LangGraph StateGraph supporting Mode A & Mode B
├── browser/
│   └── interaction_simulator.py # Safe Playwright Chromium interaction testing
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
│   ├── ocr.py                  # Pydantic BoundingBox, OCRTextElement & OCRResult schemas
│   ├── perception.py           # Pydantic PerceptionOutput & DetectedComponent schemas
│   ├── evaluation.py           # Pydantic EvaluationFinding, AggregatedEvaluationOutput & UsabilityReportOutput
│   └── interaction.py          # Pydantic InteractionSimulationResult & step schemas
├── checks/
│   └── color_analysis.py       # Measured pixel & region RGB color sampling
├── reports/
│   └── ocr_report.py           # JSON exporter for structured OCR results
├── frontend/                   # React + TypeScript + Vite + Tailwind CSS dashboard
├── tests/                      # Unit and integration tests across Phases 01-09
├── data/
│   ├── examples/               # Place sample UI screenshots here for Vision & OCR integration tests
│   └── processed/              # Saved original/processed/annotated outputs, OCR JSON & Playwright logs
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

### Phase 05–09: Multi-Agent System, LangGraph Workflow & Playwright Simulation Tests

```powershell
uv run pytest tests/test_phase05_prompts.py tests/test_perception_agent.py tests/test_phase07_agents.py tests/test_phase08_workflow.py tests/test_playwright_interaction.py -v
```

### Running the Multi-Agent Workflow (Mode A & Mode B)

- **Mode A (Screenshot-only evaluation):**
  ```python
  from workflows.usability_workflow import run_usability_workflow

  state = run_usability_workflow("data/examples/login-page-example-elearning-website.png")
  print(state["report"].overall_score, state["report"].classification)
  ```

- **Mode B (Website URL + Screenshot evaluation with Playwright Chromium):**
  ```python
  from workflows.usability_workflow import run_usability_workflow

  state = run_usability_workflow(
      "data/examples/login-page-example-elearning-website.png",
      target_url="https://example.com",
      mode="url_and_screenshot",
  )
  print(state["interaction_result"].summary)
  print(state["report"].markdown_report)
  ```

### Run Full Offline-Compatible Pytest Suite

```powershell
uv run pytest -v
```
