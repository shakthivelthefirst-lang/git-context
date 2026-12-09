# GitContext-AI — Phase 4 Known Limitations

1. **Synthetic Deterministic Datasets**: Phase 4 workloads are synthetic deterministic benchmarks (`benchmarks/datasets/*.json`); real-world open-ended natural language dialogues may show different compression ratios and QA scores.
2. **Estimated Tokenizer**: `tiktoken` is not installed in this environment; all token counts use `DeterministicTokenCounter` (`counting_method="estimated"`).
3. **Offline Deterministic Mode**: Evaluations ran without a live LLM judge or live Groq API (`openai/gpt-oss-20b`).
4. **Live PostgreSQL & Browser DOM**: Remain `NOT VERIFIED` due to missing external PostgreSQL server and Playwright / `chrome_devtools` MCP.
5. **`tracemalloc` Benchmark Overhead**: `PHASE_4_PERFORMANCE_REPORT.md` scalability timings include `tracemalloc` allocation-tracking overhead (`15.9s` `validate_dag(force_full=True)` at 2,000 commits under `tracemalloc`).
