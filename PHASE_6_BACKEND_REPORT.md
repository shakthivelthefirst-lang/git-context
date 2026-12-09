# GitContext-AI — Phase 6B Backend Report

## 1. FastAPI Backend Architecture
- **Entry Point**: `backend/main.py` (`create_app()`, OpenAPI at `/api/docs`, CORS for `localhost:5173`/`127.0.0.1:5173`, optional static serving of `frontend/dist`).
- **Dependencies & Isolation**: `backend/dependencies.py` (`get_engine_dep`, `resolve_db_path`, `resolve_demo_db_path`, path-traversal validation, strict isolation between working SQLite DB and `data/demo_gitcontext.db`).
- **Services**: Pure-Python adapters migrated from `ui/*_data.py` and `ui/demo_runner.py` into `backend/services/` (`overview_service.py`, `dag_service.py`, `memory_service.py`, `vcs_service.py`, `demo_service.py`, `benchmark_service.py`, `settings_service.py`).
- **Routers**: `health`, `overview`, `commits`, `branches`, `memory`, `diff_merge`, `rollback`, `benchmarks`, `metrics`, `demo`, `settings`.
- **Middleware & Schemas**: `backend/middleware/errors.py`, `backend/schemas/api.py`.

## 2. Diagnostic & Verification Summary
- **Root Cause of Prior Hang**: Inside the restricted Windows sandbox (`BypassSandbox: false`), `starlette.testclient.TestClient` -> `anyio.from_thread.start_blocking_portal` -> `asyncio.ProactorEventLoop._make_self_pipe()` blocked indefinitely in `socket._fallback_socketpair()` `accept()` because sandboxed loopback TCP connections are blocked.
- **Additional Defects Fixed**:
  1. `tests/test_phase6_api.py`: Replaced nonexistent `ingest_user_input`/`ingest_assistant_output` calls with `engine.ingest(StreamRecord(...))`, and `result["status"]` with `result["merged"]`.
  2. `backend/services/dag_service.py`: Replaced remaining `PALETTE["blue"]` references with `#3B82F6`.
  3. `backend/services/settings_service.py`: Replaced `TokenCounter()` protocol instantiation with `engine.token_counter`.
  4. `backend/routers/rollback.py`: Replaced `ptr.active_head_id` with `ptr.active_commit_id`.
  5. Added `self.client.close()` in `tearDown()` across all Stage 6B test classes.
- **Stage 6B Test Results (with 60s `faulthandler` bounded timeout)**:
  - `Ran 7 tests in 1.304s` — **`OK`** (`7 passed, 0 failed, 0 skipped, 0 timed-out`).
