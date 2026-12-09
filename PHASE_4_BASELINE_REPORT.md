# GitContext-AI — Phase 4 Baseline Report

## 1. Repository Inspection Summary
- **Core Engine (`gitcontext/`)**: `models.py`, `config.py`, `tokenizer.py`, `providers.py`, `arbiter.py`, `tree.py`, `assembler.py`, `vcs.py`, `engine.py`, `storage/` (`base.py`, `sqlite_backend.py`, `postgres_backend.py`).
- **Interactive UI (`app.py`, `ui/`)**: 6 pages (`overview.py`, `dag_explorer.py`, `memory_inspector.py`, `branch_manager.py`, `diff_merge.py`, `system_metrics.py`) + pure-Python data adapters (`data.py`, `dag_data.py`, `memory_data.py`, `vcs_data.py`).
- **Test Baseline**: `70 passed, 0 failed, 0 skipped` (`5.529s` via `python -m unittest discover -s tests -v`).
- **Benchmark Utilities**: No `benchmarks/` package exists yet; Phase 4 will create `benchmarks/` from scratch.

## 2. Available APIs & Data Structures
- `GitContextEngine`: `ingest()`, `ingest_batch()`, `assemble_active_context()`, `get_token_metrics()`, `verify_anchor_integrity()`, `create_branch()`, `switch_branch()`, `diff_commits()`, `diff_branches()`, `merge_branches()`, `rollback()`, `restart_from_commit()`, `reconstruct_at_commit()`, `validate_dag()`.
- `TokenCounter`: `DeterministicTokenCounter` (`counting_method="estimated"`); `TiktokenCounter` (`counting_method="exact_tokenizer"`, optional if `tiktoken` installed).

## 3. Baseline Known Limitations
1. **PostgreSQL & Groq Live Integrations**: `PostgresStorageBackend` and remote `LLMProviderAdapter` (`openai/gpt-oss-20b`) remain **NOT VERIFIED** against live external infrastructure in this environment.
2. **Browser DOM Testing**: Automated Playwright / Chrome DevTools DOM testing remains **NOT VERIFIED**.
3. **Tokenizer Mode**: `tiktoken` is not installed in this environment, so Phase 4 measurements use `DeterministicTokenCounter` (`counting_method="estimated"`), clearly labeled as estimated subword counts rather than exact API usage.
4. **Phase 3.6 Note**: Phase 4 instructions note Phase 3.6 as skipped; inspection of the workspace shows `PHASE_3_6_*.md` and checkpoint+delta storage in `sqlite_backend.py` are present from prior session work. Phase 4 benchmarks will measure the actual current codebase directly and compare against historical Phase 3.5/3.6 baselines only where directly comparable.
