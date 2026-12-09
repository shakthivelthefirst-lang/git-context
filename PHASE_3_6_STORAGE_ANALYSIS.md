# GitContext-AI — Phase 3.6 Storage Analysis

## 1. SQLite Diagnostic Measurements (500-Commit Isolated DB)
- `PRAGMA page_count`: `3,637`
- `PRAGMA page_size`: `4,096` bytes
- `PRAGMA freelist_count`: `0` (no fragmentation)
- `PRAGMA journal_mode`: `delete`
- `PRAGMA foreign_key_check`: `[]` (no FK violations)
- **Total File Size**: `14.21 MB`

## 2. Table Row Counts & Payload Breakdown
| Table | Rows | Notes |
|---|---:|---|
| `original_records` | 500 | 1 row per ingested record |
| `compressed_representations` | 500 | 1 row per kept/summarized/ephemeral rep |
| `arbiter_decisions` | 500 | 1 row per decision |
| `context_nodes` | 500 | 1 row per DAG node |
| `commits` | 500 | **12.90 MB (90.8% of DB)** in cumulative JSON columns |
| `branches` | 2 | `main` + `side` |
| `active_pointers` | 1 | Session pointer |

### `commits` JSON Column Bytes at 500 Commits
- `record_ids_json`: `4,509,000` bytes
- `distilled_summary_ids_json`: `4,491,002` bytes
- `arbiter_decision_ids_json`: `4,509,000` bytes
- `verbatim_anchor_ids_json`: `18,000` bytes
- `pruned_ephemera_ids_json`: `1,000` bytes
- **Total**: **`12.90 MB`** (`13,528,002` bytes), growing quadratically as `O(N^2)` because every commit copies all ancestor IDs.

## 3. Query Plan (`EXPLAIN QUERY PLAN`) Findings
- `get_commit`: `SEARCH commits USING INDEX sqlite_autoindex_commits_1 (commit_id=?)` (fast PK lookup).
- `list_commits`: `SEARCH commits USING INDEX idx_commits_session (session_id=?)` + **`USE TEMP B-TREE FOR ORDER BY`** (`ORDER BY rowid ASC` not needed when `idx_commits_session` is `(session_id, timestamp)` or `seq` ordered).
- `get_orig_records`: `SEARCH original_records USING INDEX idx_orig_session_topic (session_id=?)` + **`USE TEMP B-TREE FOR ORDER BY`**.
- `get_reps_by_ids`: `SEARCH compressed_representations USING INDEX sqlite_autoindex_compressed_representations_1` + **`USE TEMP B-TREE FOR ORDER BY`**.

## 4. Optimization Plan Justified by Evidence
1. **Checkpoint + Delta Commit Storage (`SQLiteStorageBackend`)**: Store full JSON arrays only for root commits, merge commits, and every 100th commit (checkpoint); store compact `delta_json` (only newly added IDs relative to `parent_commit_ids[0]`) for sequential commits. Reconstruct full `ContextCommit` transparently in `get_commit()` and `list_commits()` so `verify_hash()` and all public APIs remain 100% unchanged.
2. **SQLite WAL + `synchronous=NORMAL`**: Enable `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;` for file-backed SQLite DBs.
3. **VCS Batching & Bounded LRU Cache**: Eliminate N+1 `get_commit()` calls in `get_commit_history()` and `find_common_ancestor()`, add bounded LRU caches (`OrderedDict`, maxsize=2048) for immutable commits/representations, and cache validated DAG heads with strict invalidation on mutations.
