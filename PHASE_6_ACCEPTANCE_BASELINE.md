# GitContext-AI — Phase 6 Acceptance Baseline

## 1. Environment Audit
- **Python**: `3.14.10` (`fastapi`, `uvicorn`, `pydantic`, `httpx` installed; `streamlit` uninstalled).
- **Node.js / Frontend**: `frontend/dist/index.html` present (`tsc -b && vite build` verified).
- **Startup Scripts**: `start_app.bat`, `start_backend.bat`, `start_frontend.bat` present.
- **Browser Availability**:
  - `C:\Program Files\Google\Chrome\Application\chrome.exe`: Present (`True`).
  - `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`: Present (`True`).
  - `playwright` Python package: Installing via `pip install playwright` to drive real Chrome headless/headed for Stage 3–9 DOM validation and screenshots.
- **Known Baseline Limitations**: Live Groq/OpenRouter/PostgreSQL remain unverified offline.
