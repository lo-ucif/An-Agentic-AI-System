# Usability AI Agent

Agentic AI system for automatic usability evaluation of graphical user interfaces.

> Current status: **Phase 01 (Project Setup)** & **Phase 02 (LLM API Integration)** infrastructure.

## Project Structure

```text
usability-ai-agent/
├── app.py                      # Application entry point (Streamlit UI deferred to a later phase)
├── config/
│   ├── settings.py             # Centralized environment loading and validation
│   └── prompts/                # Individual agent System Prompts (7 markdown files)
├── agents/                     # Agent implementations (deferred to later phases)
├── graph/                      # LangGraph orchestration (deferred to later phases)
├── services/
│   ├── llm_service.py          # Centralized LangChain ChatOpenAI service (text, vision, structured output)
│   ├── image_service.py        # Screenshot validation and base64 encoding helpers
│   └── schemas.py              # Pydantic UsabilityFinding schemas
├── checks/                     # Automated usability checks (deferred)
├── browser/                    # Playwright browser automation (deferred)
├── reports/                    # Generated evaluation reports
├── tests/                      # Environment, unit, and live API tests
├── data/
│   └── examples/               # Place sample UI screenshots here for Vision testing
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

`pytesseract` is only a Python wrapper; Tesseract OCR itself must be installed separately on Windows before OCR features are enabled in later phases:

1. Download the Windows installer from the UB-Mannheim Tesseract releases:
   https://github.com/UB-Mannheim/tesseract/wiki
2. Run the installer (default path is typically `C:\Program Files\Tesseract-OCR\tesseract.exe`).
3. Add `C:\Program Files\Tesseract-OCR` to your Windows `PATH` environment variable (or configure the executable path later when OCR is implemented).
4. Verify installation in PowerShell:
   ```powershell
   tesseract --version
   ```

## Configuration

1. Copy `.env.example` to `.env` (if `.env` does not already exist):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Edit `.env` with your actual credentials and a **vision-capable** model:
   ```dotenv
   OPENAI_API_KEY=sk-...
   OPENAI_MODEL=gpt-4o-mini
   OPENAI_TEMPERATURE=0.0
   ```
   > **Important:** Make sure the selected `OPENAI_MODEL` supports image/vision input. Text-only models will fail the Vision test.

3. Never commit `.env` or expose API keys in source code.

## Running Verification Tests

### Phase 01: Environment & Schema Verification (Offline)

```powershell
uv run pytest tests/test_environment.py tests/test_config_and_schemas.py -v
```

### Phase 02: Live Text API Test

Requires a valid `OPENAI_API_KEY` and `OPENAI_MODEL` in `.env`:

```powershell
uv run python -m tests.test_llm_text
```

### Phase 02: Live Vision API Test

1. Place an example GUI screenshot (e.g., `sample_ui.png`) inside `data/examples/`.
2. Run:
   ```powershell
   uv run python -m tests.test_llm_vision
   ```
