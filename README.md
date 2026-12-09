# GitContext-AI

**Version-Controlled Semantic DAG Context Engine with BranchMerge Orchestration and Explanatory Pruning**

---

## 1. Problem Statement
Long-running AI agents accumulate tens of thousands of tokens across multi-turn conversations, tool invocations, and intermediate reasoning steps. Context windows overflow, inference latency and cost spike, and naive context-management heuristics fail:
- **Naive Truncation** drops early messages, causing **context amnesia** where permanent user instructions and safety constraints disappear.
- **Conventional Summarization** repeatedly re-compresses history, introducing **context drift**, losing exact wording, and silently overwriting constraints without auditability.

## 2. Proposed Solution & Core Innovation
**GitContext-AI** models AI-agent context memory as a **Git-style, content-addressed Directed Acyclic Graph (DAG)** paired with **explanatory, three-class compression**:
- Every context mutation is stored as an immutable **SHA-256 commit** with parent references, topic labels, token statistics, and Compression Arbiter decision logs.
- Agents and developers can **branch** for parallel explorations, **diff** commits or branches, perform **non-destructive two-parent merges** with explicit conflict resolution, and **roll back** or **reconstruct** historical context without deleting newer history.

## 3. System Architecture
```text
React 18 + TypeScript + Vite + Tailwind + React Flow + Recharts (frontend/)
        │  TanStack Query + Typed Fetch Client (/api/*)
        ▼
Python FastAPI + Pydantic v2 + GZipMiddleware (backend/)
        │  Pure-Python Service Adapters (backend/services/)
        ▼
GitContext-AI Core Engine & VCS (gitcontext/)
  ├── Classification & Compression Arbiter (arbiter.py)
  ├── Minimal Context Window Assembler (assembler.py)
  ├── Content-Addressed SHA-256 DAG & Merge Engine (vcs.py)
  └── Persistent Storage (storage/sqlite_backend.py, storage/postgres_backend.py)
```
See [docs/FINAL_SYSTEM_ARCHITECTURE.md](docs/FINAL_SYSTEM_ARCHITECTURE.md) for the full architecture specification and Mermaid diagram.

## 4. Three Memory Classes
1. **Verbatim Anchors**: Permanent user instructions, safety constraints, and critical preferences preserved **word-for-word** with SHA-256 content-hash verification. Protected against silent summarization, overwrite, or automatic garbage collection.
2. **Distilled State Summaries**: Compact milestone summaries retaining the current objective, key decisions, progress, and unresolved tasks.
3. **Pruned Execution Ephemera**: Redundant raw tool outputs and temporary execution chatter marked for garbage collection with recorded pruning reasons, while preserving useful milestone information first.

## 5. Compression Arbiter
Every memory record receives an explicit, auditable decision record containing:
- Original content reference, assigned memory class, and action (`KEEP`, `SUMMARIZE`, or `DISCARD`).
- Human-readable explanation (`reason`), original token count, resulting token count, timestamp, and topic.
- **No silent compression** is ever performed.

## 6. Git-Style Context DAG, Branching, Merging & Rollback
- **Immutable Commits**: Deterministic SHA-256 commit IDs referencing parent commits, memory representations, and token stats.
- **Branching**: Independent branch heads (`main`, feature branches) created from any historical commit; switching branches isolates active context without mutating other branches.
- **Diff & Non-Destructive Merge**: Compares commits/branches via Lowest Common Ancestor (LCA), detects opposing-directive and summary conflicts, never silently discards Verbatim Anchors, and creates a two-parent merge commit after explicit resolution.
- **Rollback & Historical Reconstruction**: Moves the active pointer non-destructively to any earlier commit while preserving all newer commits in the DAG, and reconstructs exact context windows from stored representations.

## 7. Benchmark Methodology & Measured Results
Evaluated offline against **Full History**, **Conventional Summarization**, and **Truncation** on deterministic synthetic workloads (`benchmarks/datasets/small.json`, `medium.json`, `large.json`) with fixed seeds and `DeterministicTokenCounter`:

| Workload | GitContext-AI Token Reduction | GitContext-AI Exact-Match QA | GitContext-AI Instruction Retention | Conventional / Truncation Instruction Retention |
|---|---:|---:|---:|---:|
| `small` | **73.03%** | **100.00%** | **100.00%** | 0.00% |
| `medium` | **74.14%** | **100.00%** | **100.00%** | 0.00% |
| `large` | **85.63%** | **100.00%** | **100.00%** | 0.00% |

- **Drift Recovery**: `4/4` controlled drift scenarios passed.
- **Methodology Note**: Full History exhibits negative reduction (`-9.90%` to `-6.98%`) due to wrapper formatting overhead without pruning.

## 8. Technology Stack
- **Frontend**: React 18, TypeScript 5.7, Vite 6, Tailwind CSS 3.4, React Router v7, TanStack Query v5, React Flow (`@xyflow/react` v12), Recharts v2, Framer Motion, Lucide React.
- **Backend**: Python 3.10+ (tested on 3.14.10), FastAPI, Pydantic v2, Uvicorn, SQLite (primary).

## 9. Directory Structure
```text
├── backend/          # FastAPI app, routers, Pydantic schemas, pure-Python services
├── benchmarks/       # Synthetic datasets, strategy runners, persisted CSV/JSON results
├── docs/             # System architecture, screenshot gallery, clean-machine install guide
├── frontend/         # React + TypeScript + Vite SPA
├── gitcontext/       # Core memory engine, Compression Arbiter, Assembler, SHA-256 DAG VCS
├── reports/          # Verified Google Chrome browser screenshots (reports/phase6/screenshots/)
├── tests/            # 89 automated unit, integration, concurrency, recovery & parity tests
├── start_app.bat     # Combined Windows launcher (FastAPI :8000 + Vite :5173)
├── start_backend.bat # Backend launcher (serves API + built frontend/dist)
└── start_frontend.bat# Vite dev server launcher
```

## 10. Installation, Startup, Offline Demo & Testing
```powershell
pip install -r requirements.txt
cd frontend
npm install
npm run build
```
- **Start Full Stack (Windows)**: Run `start_app.bat`, then open `http://127.0.0.1:5173` (API docs at `http://127.0.0.1:8000/api/docs`).
- **Offline Demo**: Open **Demo Center** (`/demo`) to run all 5 deterministic offline scenarios + the **5-Session TaskFlow Software Development Assistant** workflow on an isolated `data/demo_gitcontext.db` without external API keys.
- **Screenshots**: See [docs/SCREENSHOT_GALLERY.md](docs/SCREENSHOT_GALLERY.md).
- **Tests**:
  ```powershell
  python -m unittest discover -s tests -v
  ```
  Verified: **89/89 tests passing**, `npm run build` passing (`118.34 kB` gzipped entry shell), and all 9 pages verified in Google Chrome via Playwright.

## 11. Known Limitations & Future Scope
- **Limitations**:
  - Live external Groq API (`openai/gpt-oss-20b`), OpenRouter API, and PostgreSQL server are `NOT VERIFIED` in this offline environment (all core engine and demo paths run deterministically offline on SQLite).
  - Phase 3.6 storage deduplication optimizations were intentionally skipped; SQLite DB size grows with full snapshot records at high commit counts.
  - Internet-independent `pip`/`npm` installation was not tested offline.
- **Future Scope**: Content-addressed representation deduplication, live multi-provider LLM benchmarks, and multi-user authentication for hosted deployments.
