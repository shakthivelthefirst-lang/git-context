# GitContext-AI — Phase 6 Implementation Plan

1. **Stage 6A (Audit)**: Complete baseline inspection and architecture/API docs (`PHASE_6_BASELINE_REPORT.md`, `PHASE_6_MIGRATION_ARCHITECTURE.md`, `PHASE_6_API_DESIGN.md`, `PHASE_6_IMPLEMENTATION_PLAN.md`).
2. **Stage 6B (Toolchain & FastAPI Backend)**: Install `fastapi` + `httpx`, build `backend/` (`main.py`, `dependencies.py`, `schemas/`, `services/`, `routers/`, `middleware/`), and verify with `tests/test_phase6_api.py`, `test_phase6_dag_api.py`, `test_phase6_memory_api.py`, `test_phase6_demo_api.py`, `test_phase6_api_integrity.py`.
3. **Stage 6C–6D (React Foundation & Design System)**: Install Node.js LTS, scaffold `frontend/` (Vite + React + TypeScript + Tailwind CSS + React Router + TanStack Query + Lucide + Framer Motion + React Flow + Recharts), build dark-graphite shell (collapsible sidebar, top bar with branch/HEAD/DB health/global search, toast & confirmation dialogs).
4. **Stage 6E–6K (All 9 Pages)**:
   - 6E: Overview Dashboard (Recharts + backend metrics)
   - 6F: Interactive DAG Explorer (React Flow branch-lane graph + inspector)
   - 6G: Memory Inspector (Anchors, Summaries, Ephemera, Arbiter, Reconstruction)
   - 6H: Branch Manager & Diff/Merge Workspace (create/switch/rollback, diff, merge preview & conflict resolution)
   - 6I: Benchmark Results (Phase 4 persisted results + Recharts + CSV/JSON export + methodology)
   - 6J: Demo Center (5 scenarios + 5-session TaskFlow workflow on isolated demo DB)
   - 6K: System Metrics & Key-Safe Settings/About
5. **Stage 6L (Offline Mode & Startup Scripts)**: Build `frontend/dist`, create `start_backend.bat`, `start_frontend.bat`, `start_app.bat`, verify offline mode.
6. **Stage 6M (Full Validation)**: Add `tests/test_phase6_frontend_integration.py` and `tests/test_phase6_migration_parity.py`, run full regression + Playwright/HTTP checks.
7. **Stage 6N (Remove Streamlit)**: Remove `app.py`, `ui/`, `.streamlit/`, uninstall `streamlit`, update docs (`PROJECT_SETUP.md`, `PROJECT_ARCHITECTURE.md`, `DEMO_GUIDE.md`, `JUDGE_PRESENTATION_GUIDE.md`), write all Phase 6 reports, and re-run full test suite.
