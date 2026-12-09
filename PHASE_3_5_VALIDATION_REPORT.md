# GitContext-AI — Phase 3.5 Validation Report

## 1. Methodology & Environment
- **Environment**: Windows, Python 3.14.10, Streamlit 1.68.0, Plotly 7.2.0, SQLite (`sqlite3`).
- **Baseline**: `51 passed, 0 failed, 0 skipped` (`5.914s`).
- **Final Regression**: `python -m unittest discover -s tests -v` — **`58 passed, 0 failed, 0 skipped`** (`5.919s`).

## 2. Defects Discovered & Fixes Applied
1. **RecursionError at >1,000 commits (`gitcontext/vcs.py`)**: `validate_dag()` and `get_commit_history()` used recursive DFS, hitting Python's recursion limit around ~986–1,000 commits. **Fix**: Converted both to iterative DFS; verified up to 2,000 commits and covered by `test_deep_dag_over_1100_commits_no_recursion_error` + `test_iterative_dfs_empty_and_unrelated_branches`.
2. **Single-noun anchor conflict detection gap (`gitcontext/vcs.py`, `gitcontext/engine.py`)**: Short opposing directives (`"Always use ORM."` vs `"Never use ORM."`) were missed when `len(shared) >= 2` was required. **Fix**: Adjusted threshold to `1` when either phrase has a single core term (`2` for multi-term phrases), and added 4 negative test cases in `test_conflict_detection_negative_cases_no_false_positives` (zero false positives).

## 3. Validation Summary Table

| Category | Status | Evidence |
|---|---|---|
| Regression tests | **VERIFIED** | `python -m unittest discover -s tests -v`: 58 passed, 0 failed, 0 skipped (`5.919s`) |
| Deep DAG handling | **VERIFIED** | `test_deep_dag_over_1100_commits_no_recursion_error` & 2,000-commit benchmark (`task-496`) |
| Cycle detection | **VERIFIED** | `test_dag_cycle_prevention` & iterative 3-color DFS in `validate_dag()` |
| Conflict detection | **VERIFIED** | `test_phase35_integrity.py` (`Always/Never use ORM` positive + 4 negative non-conflict pairs) |
| Anchor integrity | **VERIFIED** | `test_hardening.py`, `test_ui_stage3c.py`, `test_phase35_e2e.py` |
| Branch isolation | **VERIFIED** | `test_vcs_stage2b.py`, `test_ui_stage3d_branch_manager.py`, `test_phase35_e2e.py` |
| Merge integrity | **VERIFIED** | `test_vcs_stage2c.py`, `test_ui_stage3d_diff_merge.py`, `test_phase35_integrity.py` |
| Rollback integrity | **VERIFIED** | `test_vcs_stage2b.py`, `test_ui_stage3d_branch_manager.py`, `test_phase35_e2e.py` |
| Token accounting | **VERIFIED** | `test_hardening.py`, `test_phase25_audit.py` (no double-counting, estimated vs exact labeled) |
| End-to-end workflow | **VERIFIED** | `test_phase35_e2e.py` (25-step workflow + restart persistence) |
| Browser interaction | **NOT VERIFIED** | `chrome_devtools` MCP & Playwright unavailable; HTTP endpoints verified (`200 ok`) |
| Performance | **PARTIALLY VERIFIED** | Benchmarked 100–2,000 commits (`PHASE_3_5_PERFORMANCE_REPORT.md`); quadratic DB growth noted |
| Persistence | **PARTIALLY VERIFIED** | SQLite restart recovery **VERIFIED**; PostgreSQL **NOT VERIFIED** (requires external server) |
| Security | **VERIFIED** | `test_llm_provider.py`, `test_ui_stage3a.py`, `test_phase35_integrity.py` (no key/DSN leaks) |
