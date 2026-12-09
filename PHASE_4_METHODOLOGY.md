# GitContext-AI — Phase 4 Methodology

## 1. Experimental Setup & Environment
- **OS / Python**: Windows 11 (`Windows-11-10.0.26300-SP0`), Python `3.14.10`.
- **Tokenizer**: `DeterministicTokenCounter` (`counting_method="estimated"`), ~4 chars/subword regex estimator.
- **Mode**: Deterministic offline execution (no external LLM APIs required).

## 2. Workloads (`benchmarks/config/workloads.json`)
- **Small** (`seed=42`): 21 turns, 12 evaluation questions, 1 session, 3 topics, truncation budget 180 tokens.
- **Medium** (`seed=108`): 90 turns, 50 evaluation questions, 2 sessions, 4 topics, truncation budget 320 tokens.
- **Large** (`seed=2026`): 206 turns, 82 evaluation questions, 2 sessions, 5 topics, truncation budget 450 tokens.

## 3. Comparison Strategies
1. **Full History**: Retains every turn verbatim with formatting headers.
2. **Conventional Summarization**: Rolling `ExtractiveSummarizer` capped to recent buffer (`keep_recent=4`, `max_summary_chars=180`), no Verbatim Anchors or DAG.
3. **Truncation**: Retains most recent turns within `truncation_budget_tokens`.
4. **GitContext-AI**: Full `GitContextEngine` pipeline with Verbatim Anchors, Distilled State Summaries, Pruned Execution Ephemera, and active-branch reconstruction.
