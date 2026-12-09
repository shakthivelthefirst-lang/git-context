# GitContext-AI — Phase 6 Offline Mode Report

- **Zero External Cloud Requirements**: Works without Groq API keys, OpenRouter API keys, PostgreSQL, or internet access.
- **Persistence**: Local SQLite (`gitcontext.db` for working data, `data/demo_gitcontext.db` strictly isolated for Demo Center).
- **Deterministic Offline Engine**: Uses `DeterministicTokenCounter`, rule-based classification, and extractive milestone summarization.
- **Dual Serving & Windows Launchers**:
  - `start_backend.bat`: Launches FastAPI + Uvicorn on `http://127.0.0.1:8000` (and serves built `frontend/dist` when present).
  - `start_frontend.bat`: Launches Vite dev server on `http://127.0.0.1:5173` proxying `/api` to `:8000`.
  - `start_app.bat`: Launches both backend and frontend reliably.
