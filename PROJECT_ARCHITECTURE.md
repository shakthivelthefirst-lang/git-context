# GitContext-AI — Project Architecture

GitContext-AI is a **Version-Controlled Semantic DAG Context Engine with BranchMerge Orchestration and Explanatory Pruning**.

## Layers
1. **Core Memory & VCS Engine (`gitcontext/`)**:
   - `models.py`: Immutable SHA-256 `ContextCommit`, `Branch`, `ActiveContextPointer`, `StreamRecord`, `CompressedRepresentation`, `ArbiterDecision`, `ContextDiff`, `MergeResult`.
   - `arbiter.py` & `assembler.py`: Three-class memory classification (`Verbatim Anchors`, `Distilled State Summaries`, `Pruned Execution Ephemera`) and minimal active context window assembly.
   - `vcs.py` & `engine.py`: Content-addressed DAG commits, branch isolation, diffing, non-destructive two-parent merges with explicit conflict resolution, and rollback.
   - `storage/`: `SQLiteStorageBackend` (primary) and `PostgreSQLStorageBackend`.
2. **FastAPI REST Layer (`backend/`)**:
   - `main.py`, `dependencies.py`, `middleware/errors.py`, `schemas/api.py`.
   - `services/`: Pure-Python adapters (`overview_service.py`, `dag_service.py`, `memory_service.py`, `vcs_service.py`, `demo_service.py`, `benchmark_service.py`, `settings_service.py`).
   - `routers/`: 11 thin routers (`/api/health`, `/api/overview`, `/api/commits`, `/api/branches`, `/api/memory`, `/api/diff/*`, `/api/merge/*`, `/api/rollback/*`, `/api/benchmarks`, `/api/metrics`, `/api/demo/*`, `/api/settings`).
3. **Standalone React Web App (`frontend/`)**:
   - React + TypeScript + Vite + Tailwind CSS + React Router + TanStack Query + React Flow (`@xyflow/react`) + Recharts + Framer Motion.
   - 9 routes: Overview (`/`), DAG Explorer (`/dag`), Memory Inspector (`/memory`), Branch Manager (`/branches`), Diff & Merge (`/diff-merge`), Benchmark Results (`/benchmarks`), System Metrics (`/metrics`), Demo Center (`/demo`), Settings / About (`/settings`).
