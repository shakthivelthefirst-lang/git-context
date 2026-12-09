# GitContext-AI — Final System Architecture

## 1. High-Level Architecture Diagram
```mermaid
flowchart LR
    UI["React 18 + TypeScript + Vite SPA<br/>(React Flow DAG, Recharts, TanStack Query)"] -->|"/api/* (JSON / GZip)"| API["FastAPI REST Layer<br/>(backend/main.py, 11 Routers, Pydantic v2)"]
    API --> SVC["Pure-Python Service Adapters<br/>(backend/services/*)"]
    SVC --> ENG["GitContextEngine<br/>(gitcontext/engine.py)"]
    ENG --> ARB["Compression Arbiter & Classifier<br/>(gitcontext/arbiter.py)"]
    ENG --> ASM["Active Context Assembler<br/>(gitcontext/assembler.py)"]
    ENG --> VCS["SHA-256 DAG & Merge Engine<br/>(gitcontext/vcs.py)"]
    VCS --> ST["StorageBackend<br/>(SQLiteStorageBackend / PostgreSQLStorageBackend)"]
    ST --> WDB[("gitcontext.db<br/>Working DB")]
    SVC --> DDB[("data/demo_gitcontext.db<br/>Isolated Demo DB")]
```

## 2. Core Processing Flow
`User/Agent StreamRecord` → `Memory Classification (Verbatim Anchor / Distilled Summary / Pruned Ephemera)` → `Compression Arbiter (KEEP / SUMMARIZE / DISCARD + reason + token counts)` → `CompressedRepresentation Storage` → `SHA-256 Immutable ContextCommit in DAG` → `Branch / Diff / Two-Parent Merge / Rollback` → `Minimal Active Context Window Reconstruction`.

## 3. Component Responsibilities
- **Frontend (`frontend/`)**:
  - Route-based lazy loading (`React.lazy` + `Suspense` + `ErrorBoundary`) across 9 pages.
  - `DAGExplorerPage.tsx`: Deterministic branch-lane topological graph rendered via `@xyflow/react` with `React.memo` commit nodes.
  - `OverviewPage.tsx` & `BenchmarksPage.tsx`: Analytics rendered via `recharts`.
  - Centralized typed fetch client (`frontend/src/services/api.ts`) + TanStack Query caching.
- **Backend (`backend/`)**:
  - Thin FastAPI routers (`/api/health`, `/api/overview`, `/api/commits`, `/api/branches`, `/api/memory`, `/api/diff/*`, `/api/merge/*`, `/api/rollback/*`, `/api/benchmarks`, `/api/metrics`, `/api/demo/*`, `/api/settings`).
  - `GZipMiddleware`, CORS restricted to local Vite origins, path-traversal guards (`dependencies.py`), and key-safe settings (`settings_service.py`).
- **Core Engine (`gitcontext/`)**:
  - Model-independent provider abstraction (`providers.py`) with automatic rule-based/extractive fallback when offline or when remote providers fail.
  - Iterative DFS DAG validation (`vcs.py`) supporting >1,100-commit deep histories without `RecursionError`.
  - Transaction-safe SQLite persistence (`sqlite_backend.py`) with `PRAGMA integrity_check` and `PRAGMA foreign_key_check` verification.

## 4. External Provider Limitations
Live Groq (`openai/gpt-oss-20b`), OpenRouter, and PostgreSQL integrations are implemented behind abstractions but remain `NOT VERIFIED` in this offline environment. All core workflows and demos execute deterministically offline on SQLite.
