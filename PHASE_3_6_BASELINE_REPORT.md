# GitContext-AI — Phase 3.6 Baseline Report

## 1. Existing Architecture & Storage Strategy
- **Engine**: `GitContextEngine` (`gitcontext/engine.py`) + `VersionControlEngine` (`gitcontext/vcs.py`).
- **Storage**: `SQLiteStorageBackend` (`gitcontext/storage/sqlite_backend.py`) with 7 tables: `original_records`, `compressed_representations`, `arbiter_decisions`, `context_nodes`, `commits`, `branches`, and `active_pointers`.
- **Commit Strategy**: On every `ingest()`, `GitContextEngine` copies the parent commit's `record_ids`, `verbatim_anchor_ids`, `distilled_summary_ids`, `pruned_ephemera_ids`, and `arbiter_decision_ids`, appends the new IDs, computes a SHA-256 `commit_id`, and writes the full cumulative JSON arrays into `commits`.

## 2. Reproduced Baseline Benchmark (Phase 3.5)
- **Regression Suite**: `58 passed, 0 failed, 0 skipped` (`5.919s`).

| Commits | SQLite DB Size | Commit Setup | History Median | DAG Validation Median | Branch Switch Median | Diff Median | Merge Preview Median | Rollback Median |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 0.86 MB | 0.87s (8.66 ms/c) | 23.4 ms | 5.8 ms | 3.5 ms | 1.1 ms | 19.6 ms | 4.3 ms |
| 500 | 14.25 MB | 5.12s (10.25 ms/c) | 186.3 ms | 145.8 ms | 3.6 ms | 3.1 ms | 136.6 ms | 4.2 ms |
| 1,000 | 54.18 MB | 12.15s (12.15 ms/c) | 507.3 ms | 614.0 ms | 3.6 ms | 7.8 ms | 348.9 ms | 4.4 ms |
| 2,000 | 211.36 MB | 32.37s (16.19 ms/c) | 1,604.2 ms | 2,416.4 ms | 3.6 ms | 12.7 ms | 1,199.3 ms | 5.7 ms |

## 3. Suspected Bottlenecks Identified
1. **Cumulative JSON snapshot duplication in `commits`** (`O(N^2)` storage & serialization).
2. **Per-commit `get_commit()` N+1 queries** in `get_commit_history()` and `find_common_ancestor()`.
3. **Full `list_commits()` + SHA-256 re-hashing on every `validate_dag()`** without bounded incremental caching.
4. **SQLite `delete` journal mode & `USE TEMP B-TREE FOR ORDER BY`** on `list_commits` / `get_orig_records`.
