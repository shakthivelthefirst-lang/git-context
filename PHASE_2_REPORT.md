# GitContext-AI — Phase 2 Implementation Report

## 1. Commit Structure & DAG Architecture
- **Model**: `ContextCommit` (`gitcontext/models.py`)
- **Content Addressing**: `commit_id` is computed as a deterministic SHA-256 digest of `parent_commit_ids`, `timestamp`, `topic`, `session_id`, `record_ids`, `verbatim_anchor_ids`, `distilled_summary_ids`, `pruned_ephemera_ids`, `arbiter_decision_ids`, `token_stats`, `message`, `is_merge`, and `merge_metadata`.
- **Immutability & Integrity**: `save_commit` rejects duplicate `commit_id` inserts; `validate_dag(session_id)` verifies SHA-256 hashes, parent commit existence, 2-parent merge invariants, and acyclicity (3-color DFS).

## 2. Branch Operations
- `main` branch is initialized automatically per session.
- `create_branch(session_id, branch_name, from_commit_id)` creates an independent branch pointer from any historical commit or active head.
- `switch_branch(session_id, branch_name)` updates `ActiveContextPointer` in persistent storage without mutating other branches.
- `assemble_active_context(session_id, branch=...)` reconstructs memory scoped to that branch's head commit.

## 3. Diff Logic
- `diff_commits(base_commit_id, target_commit_id)` and `diff_branches(session_id, base_branch, target_branch)` return a structured `ContextDiff` containing:
  - `added_record_ids` & `removed_record_ids`
  - `modified_summaries` & `classification_changes`
  - `anchor_changes` (`added` / `removed`)
  - `decision_changes` (`added` / `removed`)
  - `token_delta` across all tracked token metrics

## 4. Merge Conflict Handling
- `merge_branches(session_id, source_branch, target_branch, resolutions=None)` locates the lowest common ancestor (LCA) in the DAG via `find_common_ancestor`.
- Detects opposing Verbatim Anchor directives (`anchor_conflict`) and divergent summaries for the same `record_id` (`summary_conflict`).
- Never silently resolves conflicting permanent instructions: if unresolved conflicts exist, returns `MergeResult(merged=False, conflicts=..., merge_commit=None)`.
- When clean or explicitly resolved via `resolutions`, creates a 2-parent merge commit (`is_merge=True`, `parent_commit_ids=[target_head, source_head]`), preserving all Verbatim Anchors and both original branch histories.

## 5. Rollback & Restart Process
- `rollback(session_id, target_commit_id)` updates `ActiveContextPointer.active_commit_id` to any historical commit in the session without deleting newer commits.
- `reconstruct_at_commit(session_id, commit_id)` reconstructs the exact active context window at that commit.
- `restart_from_commit(session_id, commit_id, new_branch_name=...)` restarts work from a historical commit on a new branch or rolled-back pointer.

## 6. Storage Extensions
- Extended `StorageBackend`, `SQLiteStorageBackend`, and `PostgresStorageBackend` with `commits`, `branches`, and `active_pointers` tables using transactional writes and rollback on error.

## 7. Test Results
- `python -m unittest discover -s tests -v`: **28/28 tests passed in 0.170s** (covering all Phase 1, Phase 1.5, Stage 2A, Stage 2B, and Stage 2C suites).

## 8. Known Limitations
- `PostgresStorageBackend` Phase 2 tables and methods are implemented and syntax-verified, but were not executed against a live PostgreSQL server because PostgreSQL and `psycopg` are not installed in this environment.
- Live Groq (`openai/gpt-oss-20b`) API calls were not executed because `LLM_API_KEY` / `GROQ_API_KEY` is not configured in `.env`.
- Graphical UI (Phase 3) is intentionally not implemented in Phase 2.
