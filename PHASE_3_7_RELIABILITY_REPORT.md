# GitContext-AI — Phase 3.7 Reliability Report

## 1. Test Methodology & Baseline
- **Baseline**: `62 passed, 0 failed, 0 skipped` (`5.266s`).
- **Final Regression (`python -m unittest discover -s tests -v`)**: **`70 passed, 0 failed, 0 skipped`** (`5.529s`), adding:
  - `tests/test_phase37_concurrency.py`
  - `tests/test_phase37_failure_recovery.py`
  - `tests/test_phase37_database_recovery.py`
  - `tests/test_phase37_cache_reliability.py`
  - `tests/test_phase37_long_running.py`

## 2. Defects Discovered & Fixes Applied
1. **Thread-safety race on shared `SQLiteStorageBackend`**: `get_branch()`, `save_branch()`, `get_commit()`, `list_commits()`, `save_ingestion()`, and `set_active_pointer()` were not guarded by `self._lock`, causing `sqlite3.InterfaceError` under concurrent threads. **Fix**: Guarded all `self._conn` operations with `threading.RLock()` and removed instance-local `_session_commit_counts` drift.
2. **File-handle leak on corrupt DBs**: `SQLiteStorageBackend.__init__` left `self._conn` open when `PRAGMA` setup raised `sqlite3.DatabaseError`. **Fix**: Wrapped `__init__` pragma setup in `try/except` closing `self._conn` before re-raising.
3. **Non-atomic commit + branch + pointer update**: `create_commit()` previously ran 3 separate transactions. **Fix**: Implemented `save_commit_atomic()` in `StorageBackend` and `SQLiteStorageBackend` so commit, branch head, and active pointer commit or roll back together.

## 3. Long-Running Session Workload (Observed)
- **Workload**: 152 commits (anchors, summaries, ephemera, branching, merge, rollback, restart).
- **Measured**: `elapsed = 0.157 s`, `peak_traced_memory = 0.70 MB`, `checkpointed DB size = 448.0 KB`, `0` errors.

## 4. Summary Status

| Area | Status | Evidence |
|---|---|---|
| SQLite Concurrency | **VERIFIED** | `test_phase37_concurrency.py` (multi-engine & multi-thread) |
| Transaction Atomicity | **VERIFIED** | `test_phase37_failure_recovery.py` (trigger-injected rollback) |
| Database & WAL Recovery | **VERIFIED** | `test_phase37_database_recovery.py` (`integrity_check`, `backup_to`) |
| Cache Reliability | **VERIFIED** | `test_phase37_cache_reliability.py` (multi-engine authoritative DB reads) |
| Long-Running Stability | **VERIFIED** | `test_phase37_long_running.py` (`0.70 MB` peak RAM, `448 KB` DB) |
| Security & Secret Handling | **VERIFIED** | Parameterized SQL, `.gitignore` `.env`, no key leaks in logs/UI |
| Live PostgreSQL / Groq / Browser DOM | **NOT VERIFIED** | Requires external server, API key, or Playwright/Chrome DevTools MCP |
