# AI Usability Analyzer — Frontend Dashboard

React + TypeScript + Vite + Tailwind CSS dashboard for the **Agentic AI System for Automatic Usability Evaluation of Graphical Interfaces**.

## Setup & Development

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

## Backend Integration Notes

- Set `VITE_API_URL=http://localhost:8000` in `frontend/.env`.
- The existing Python backend (`app.py`, `services/`, `schemas/`, `reports/`) currently implements local Python services and Pydantic models without exposing an HTTP API server.
- Once you expose an HTTP upload endpoint on the Python backend, set `VITE_ANALYZE_ENDPOINT=/your-route` in `frontend/.env`.
- All TypeScript response interfaces in `src/types/analysis.ts` are aligned with the Python Pydantic schemas (`ImageMetadata`, `ImageProcessingResult`, `OCRResult`, `UsabilityFinding`). No mock or fabricated analysis results are generated when the backend is unavailable.

## Build & Type Check

```powershell
npm run lint
npm run build
```
