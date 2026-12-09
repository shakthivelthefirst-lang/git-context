# GitContext-AI — Phase 6 Migration Architecture

## 1. Architectural Principle
Preserve `gitcontext/` (Phase 1–4 core memory engine, VCS engine, storage backends, tokenizer, arbiter, assembler, providers) and `benchmarks/` completely intact. Replace only the presentation layer by introducing a clean FastAPI REST API (`backend/`) and a standalone React + TypeScript + Vite SPA (`frontend/`).

## 2. Target Architecture
```text
frontend/ (React 18/19 + TypeScript + Vite + Tailwind + React Flow + Recharts + Framer Motion)
   │  TanStack Query + Typed Fetch Client (/api/*)
   ▼
backend/ (FastAPI + Pydantic v2 + Uvicorn)
   ├── routers/      (thin HTTP handlers + validation)
   ├── schemas/      (Pydantic request/response models)
   ├── services/     (migrated pure-Python adapters from ui/*_data.py & ui/demo_runner.py)
   ├── dependencies.py (DB path resolution, engine lifecycle, demo DB isolation)
   └── middleware/   (CORS for localhost:5173, structured error handling)
   │
   ▼
gitcontext/ (Unchanged core engine, VCS, SQLiteStorageBackend, providers, tokenizer)
   ├── gitcontext.db            (working database)
   └── data/demo_gitcontext.db  (isolated deterministic demo database)
```

## 3. Key Design Decisions
1. **Service Layer Extraction**: Migrate pure-Python adapter functions (`ui/data.py`, `ui/dag_data.py`, `ui/memory_data.py`, `ui/vcs_data.py`, `ui/demo_runner.py`) into `backend/services/` so Stage 6N can cleanly remove `ui/` and `app.py` without breaking any backend API.
2. **Database Isolation**: Working DB (`gitcontext.db` or configured `db_path`) and demo DB (`data/demo_gitcontext.db`) remain strictly separated. All mutations validate inputs and use existing SQLite transactions.
3. **Deterministic React Flow DAG**: Use a branch-lane topological layout in React Flow with custom commit nodes, 2-parent merge edges, ancestry highlighting, and zoom/pan/fit-view.
4. **Dual-Mode Serving**: Vite dev server (`:5173`) proxies `/api` to FastAPI (`:8000`) during development; FastAPI also serves built `frontend/dist` when present for single-process offline demos.
5. **Key-Safe Configuration**: Settings and health endpoints never return `GROQ_API_KEY`, `OPENROUTER_API_KEY`, or raw DB credentials—only boolean availability flags.
