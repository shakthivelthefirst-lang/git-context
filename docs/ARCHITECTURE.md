# GitContext-AI — Phase 1 Architecture & Core Memory Engine

## 1. Overview

**GitContext-AI** is a Version-Controlled Semantic DAG Context Engine for long-running AI agents. Phase 1 establishes the foundational, model-independent memory pipeline, transparent Compression Arbiter, persistent storage separating raw and compressed memory, and measurable token accounting.

## 2. Phase 1 Pipeline

```text
Agent Task Execution & Tool Action Stream (StreamRecord)
  └─▶ Hierarchical Context Tree Generator (ContextNode with SHA-256 DAG links)
        └─▶ Dynamic Context Pruning & Summarizer (MemoryClassifier + MemorySummarizer)
              └─▶ Compression Arbiter (ArbiterDecision: KEEP | SUMMARIZE | DISCARD)
                    ├─▶ Memory Storage & Retrieval (PostgreSQL / SQLite)
                    └─▶ Minimal Active Context Window Assembler (ActiveContextWindow)
```

## 3. Three Memory Classes

| Memory Class | Action | Purpose | Invariant |
| :--- | :--- | :--- | :--- |
| **Verbatim Anchors** (`VERBATIM_ANCHOR`) | `KEEP` | Permanent user instructions, safety constraints, preferences | Exact original wording preserved; never silently summarized or discarded |
| **Distilled State Summaries** (`DISTILLED_SUMMARY`) | `SUMMARIZE` | Milestones, objectives, decisions, progress | Retains working context concisely without redundancy |
| **Pruned Execution Ephemera** (`PRUNED_EPHEMERA`) | `DISCARD` | Raw tool outputs, logs, temporary execution dumps | Extracts any milestone note before marking disposable for GC |

## 4. Compression Arbiter

Every record produces an `ArbiterDecision` containing:
- `original_content`
- `assigned_class` (`VERBATIM_ANCHOR`, `DISTILLED_SUMMARY`, `PRUNED_EPHEMERA`)
- `action` (`KEEP`, `SUMMARIZE`, `DISCARD`)
- `reason` (plain-language explanation)
- `original_tokens` & `resulting_tokens`
- `timestamp` & `topic`

Silent compression is never performed.

## 5. Storage & Phase 2 Readiness

The `StorageBackend` interface (`PostgresStorageBackend` and `SQLiteStorageBackend`) separates:
1. `original_records`: immutable raw stream events.
2. `compressed_representations`: kept anchors, distilled summaries, and GC-eligible ephemera markers.
3. `arbiter_decisions`: full audit trail of compression decisions.
4. `context_nodes`: topic-grouped tree nodes with deterministic SHA-256 `node_id` and `commit_parent_hashes`, preparing the DAG structure for Phase 2's Git-style Commit & Branch Engine (branch, diff, merge, rollback).

## 6. Token Counting & Accounting Methodology

`DeterministicTokenCounter` (`counting_method="estimated"`) splits text into alphanumeric subword chunks (~4 characters/subword) and punctuation symbols to provide reproducible, model-independent token estimates without external dependencies. `TiktokenCounter` (`counting_method="exact_tokenizer"`) is supported when `tiktoken` is installed. Remote provider usage (`prompt_tokens`, `completion_tokens`, `total_tokens`) is tracked separately in `ProviderUsageSummary` and never conflated with local estimates. Preserved milestone notes extracted from `PRUNED_EPHEMERA` are tracked in `preserved_milestone_tokens` independently of `distilled_summary_tokens` to prevent double-counting.

## 7. Phase 1.5 Hardening Guarantees

- **LLM Provider Adapter**: Supports `offline`, `groq` (default `openai/gpt-oss-20b`), `gemini`, `openai`, and `anthropic` with configurable timeouts, exponential-backoff retries on transient errors, structured JSON validation, and safe fallback without exposing API keys.
- **Verbatim Anchor Integrity**: SHA-256 `source_content_hash` verification, duplicate anchor deduplication in active windows, opposing-directive conflict detection (`verify_anchor_integrity`), and GC protection.
- **Pruned Ephemera Recovery**: Original records remain queryable by `record_id` (`get_record_by_id`) or via `get_pruned_records` even after `purge_ephemera`.

## 8. Phase 2: Git-Style Semantic DAG Version Control Engine

Implemented in `gitcontext/vcs.py` (`VersionControlEngine`) and integrated into `GitContextEngine`:

- **Commit Engine**: Every turn (or explicit commit) creates an immutable, SHA-256 content-addressed `ContextCommit` containing `commit_id`, `parent_commit_ids` (0 for root, 1 for sequential, 2 for merge), `timestamp`, `topic`, `session_id`, `record_ids`, `verbatim_anchor_ids`, `distilled_summary_ids`, `pruned_ephemera_ids`, `arbiter_decision_ids`, `token_stats`, `message`, `is_merge`, and `merge_metadata`. Commits can never be silently overwritten.
- **DAG Integrity**: `validate_dag(session_id)` verifies SHA-256 commit hashes, parent existence, merge ancestry (2 parents), and acyclicity via 3-color DFS.
- **Branch Engine**: Auto-initializes `main`, supports branching from any historical commit (`create_branch`), switching (`switch_branch`), independent branch heads, branch-scoped context assembly (`assemble_active_context(..., branch=...)`), and SQLite/PostgreSQL persistence.
- **Diff Engine**: `diff_commits` and `diff_branches` compute structured `ContextDiff` reports (`added_record_ids`, `removed_record_ids`, `modified_summaries`, `anchor_changes`, `classification_changes`, `decision_changes`, and `token_delta`).
- **Merge Engine**: `merge_branches` performs non-destructive 3-way-style DAG merging: identifies the lowest common ancestor (LCA), detects conflicting Verbatim Anchors and divergent summaries, blocks automatic merge on unresolved conflicts, preserves all Verbatim Anchors and both original branch histories, and produces a 2-parent merge commit once resolved.
- **Rollback & Restart**: `rollback(session_id, target_commit_id)` and `restart_from_commit(session_id, commit_id, new_branch_name)` update the `ActiveContextPointer` or branch from any historical commit without deleting newer commits.

## 9. Phase 2.5 Audit Guarantees

- **Deduplicated Commit & Merge Token Accounting**: `ingest()`, `merge_branches()`, and `get_token_metrics()` deduplicate representations by `(memory_class, topic, compressed_content)` and scope metrics to the active commit/branch so `commit.token_stats`, `diff_commits()`, and `assemble_active_context()` remain consistent.
- **Strict Merge & DAG Guards**: Rejects self-merges, unrelated-history merges (`allow_unrelated=False`), empty conflict resolutions, and non-merge commits with multiple parents.
- **SQLite Scale Safety**: `get_representations_by_ids()` chunks queries into batches of 500 to avoid SQLite's variable-number limit on large commit histories.
- **Iterative DAG Traversal (Phase 3.5)**: `validate_dag()` and `get_commit_history()` use iterative DFS to support deep histories (2,000+ commits) without hitting Python recursion limits, and anchor conflict detection handles both multi-term and single-noun opposing directives.

## 11. Phase 3.6: Storage & VCS Performance Optimizations

- **Checkpoint + Delta Commit Storage (`SQLiteStorageBackend`)**: Sequential non-merge commits store compact `delta_json` relative to `parent_commit_ids[0]` between full checkpoints every `100` commits (`storage_mode='full'|'delta'`), reducing 2,000-commit SQLite DB size from `211.36 MB` to `6.27 MB` while reconstructing identical `ContextCommit` objects that pass `verify_hash()`.
- **SQLite WAL & Bounded Caches**: File-backed SQLite uses `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;` with bounded `OrderedDict` LRU caches (`maxsize=2048`) for immutable commits and representations (invalidated on `purge_ephemera`), plus a bounded `(session_id, count, latest_cid)` cache in `VersionControlEngine.validate_dag()`.

## 10. Phase 3: Interactive Developer UI (`app.py` & `ui/`)

- **Entry Point**: `app.py` — Streamlit console with persistent sidebar navigation, session selector, and persistent top status bar.
- **Design System**: `ui/styles/theme.py` (dark-first palette) and `ui/components/widgets.py` (metric cards, status badges, empty states, confirmation dialogs, banners).
- **Pages & Pure-Python Data Adapters**:
  - `Overview` (`ui/pages/overview.py`, `ui/data.py`): Session KPIs, 5 Plotly analytics charts, recent commits, and system health.
  - `DAG Explorer` (`ui/pages/dag_explorer.py`, `ui/dag_data.py`, `ui/components/dag_graph.py`): Git-lane Plotly DAG, ancestry/descendant highlighting, search/filters, Commit Inspector, and Branch Visualization.
  - `Memory Inspector` (`ui/pages/memory_inspector.py`, `ui/memory_data.py`): Verbatim Anchors, Distilled Summaries, Pruned Ephemera (GC vs purged status), Compression Arbiter explorer, Historical Reconstruction, and Commit Comparison.
  - `Branch Manager` (`ui/pages/branch_manager.py`, `ui/vcs_data.py`): Branch overview, validated branch creation, confirmed branch switching, ancestry comparison, and non-destructive Rollback / Historical Restart.
  - `Diff & Merge` (`ui/pages/diff_merge.py`, `ui/vcs_data.py`): Commit Diff, Branch Diff, non-mutating Merge Preview, explicit Conflict Resolution, and confirmed 2-parent Merge execution.
  - `System Metrics` (`ui/pages/system_metrics.py`, `ui/vcs_data.py`): Memory, VCS, Storage, Provider/Tokenizer status (key-safe), and optional isolated in-memory benchmark.
