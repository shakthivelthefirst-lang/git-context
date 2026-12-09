# GitContext-AI — Judge Q&A Preparation

- **Why use a DAG instead of a conventional database history?**
  A DAG supports non-linear branching for parallel agent explorations, Lowest Common Ancestor (LCA) diffing, and two-parent merges while keeping every historical state immutable and content-addressed via SHA-256.
- **How are permanent instructions protected?**
  They are classified as **Verbatim Anchors**, stored with exact original wording and a SHA-256 content hash (`verify_anchor_integrity`), excluded from remote summarization, and protected from automatic garbage collection.
- **How does the system detect conflicting instructions?**
  During merge preview/execution (`vcs.py`), opposing directives (e.g., `Always use ORM.` vs `Never use ORM.`) are detected semantically/structurally and surfaced as `MergeConflict` items requiring explicit user resolution (`keep_both`, `keep_source`, `keep_target`).
- **How does rollback work?**
  `rollback()` / `restart_from_commit()` moves the `ActiveContextPointer` (`active_commit_id`) to an earlier commit without deleting any newer commits from the DAG.
- **How are branches isolated?**
  Each `Branch` maintains an independent `head_commit_id` in SQLite; context assembly (`assembler.py`) traverses only the ancestry of the active branch's HEAD.
- **How is token reduction measured?**
  `((Original Tokens - Active Context Tokens) / Original Tokens) * 100` using `DeterministicTokenCounter` (or `tiktoken` when configured), with explicit separation between estimated and provider-reported counts and no double-counting.
- **How do you measure answer quality & permanent context drift?**
  Phase 4 evaluates exact-match accuracy, fact retrieval, instruction retention, and contradiction handling on deterministic QA datasets (`benchmarks/metrics.py`), and verifies `4/4` controlled drift scenarios recover prior constraints via rollback/reconstruction.
- **Is the system model-independent and offline-capable?**
  Yes. `providers.py` abstracts LLM classification/summarization behind a model-independent interface and automatically falls back to deterministic rule-based classification and extractive summarization offline.
- **What happens when an LLM provider is unavailable?**
  Transient errors retry with backoff; persistent timeouts or invalid JSON fall back cleanly to the deterministic offline engine without exposing API keys.
- **What are the limitations and how would it scale?**
  Live external Groq/OpenRouter/PostgreSQL runs are unverified offline, and Phase 3.6 representation deduplication was skipped (so SQLite grows with snapshot records at 2,000+ commits). Enabling content-addressed deduplication and PostgreSQL pooling addresses multi-tenant scale.
