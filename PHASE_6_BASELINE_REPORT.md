# GitContext-AI — Phase 6 Baseline Report

## 1. Executive Summary
- **Project**: GitContext-AI — Version-Controlled Semantic DAG Context Engine with BranchMerge Orchestration and Explanatory Pruning
- **Baseline Test Suite**: `python -m unittest discover -s tests` → **`Ran 80 tests in 27.109s` — `OK` (80 passed, 0 failed, 0 skipped)**.
- **Current Runtime Stack**:
  - Core Engine: Pure Python (`gitcontext/`) on Python `3.14.10` with SQLite persistence (`gitcontext.db` / `data/demo_gitcontext.db`).
  - Current UI: Streamlit (`app.py`, `ui/pages/*.py`, `ui/components/*.py`, `ui/styles/theme.py`).
  - Pure-Python UI Data Adapters: `ui/data.py`, `ui/dag_data.py`, `ui/memory_data.py`, `ui/vcs_data.py`, `ui/demo_runner.py`.
  - Benchmarks: `benchmarks/results/benchmark_summary.json`, `strategy_comparison.csv`, `drift_recovery.csv`, `scalability.csv`.

## 2. Streamlit Dependency Inventory
Files currently importing or referencing `streamlit`:
- `app.py` (entry point, sidebar navigation, session/DB selector, persistent status bar)
- `ui/components/widgets.py`
- `ui/pages/overview.py`
- `ui/pages/dag_explorer.py`
- `ui/pages/memory_inspector.py`
- `ui/pages/branch_manager.py`
- `ui/pages/diff_merge.py`
- `ui/pages/benchmarks.py`
- `ui/pages/system_metrics.py`
- `ui/pages/demo_center.py`
- `ui/pages/settings_about.py`
- Tests referencing Streamlit bare/AppTest execution: `tests/test_ui_stage3a.py`, `tests/test_phase4_benchmark_runner.py` (comments/render checks).

## 3. Environment Toolchain Check
- Python: `3.14.10` (with `uvicorn 0.56.0` installed).
- `fastapi` & `httpx`: Not yet installed (will be installed in Stage 6B).
- `node` / `npm`: Not yet installed (will be installed in Stage 6C).
- Browser automation (`playwright` / `chrome_devtools` MCP): Not currently installed.

## 4. Feature Parity Matrix
| Existing Feature (Streamlit) | New React Feature | Backend API | Test Status |
|---|---|---|---|
| Overview (`ui/pages/overview.py`) | Dashboard (`/`) | `GET /api/overview` | Pending |
| DAG Explorer (`ui/pages/dag_explorer.py`) | Interactive React Flow DAG (`/dag`) | `GET /api/commits`, `GET /api/branches` | Pending |
| Memory Inspector (`ui/pages/memory_inspector.py`) | Memory Explorer (`/memory`) | `GET /api/memory`, `GET /api/memory/reconstruct` | Pending |
| Branch Manager (`ui/pages/branch_manager.py`) | Branch Management (`/branches`) | `GET/POST /api/branches`, `POST /api/rollback` | Pending |
| Diff & Merge (`ui/pages/diff_merge.py`) | Diff & Merge Workspace (`/diff-merge`) | `GET /api/diff/*`, `POST /api/merge/*` | Pending |
| Benchmark Results (`ui/pages/benchmarks.py`) | Analytics (`/benchmarks`) | `GET /api/benchmarks` | Pending |
| System Metrics (`ui/pages/system_metrics.py`) | System Monitor (`/metrics`) | `GET /api/metrics` | Pending |
| Demo Center (`ui/pages/demo_center.py`) | Interactive Demo (`/demo`) | `POST /api/demo/run`, `POST /api/demo/reset` | Pending |
| Settings / About (`ui/pages/settings_about.py`) | Settings (`/settings`) | `GET /api/settings`, `GET /api/health` | Pending |
