# GitContext-AI — Phase 5 Known Limitations

1. **Automated Browser DOM Testing**: `NOT VERIFIED` (`chrome_devtools` MCP and Playwright are unavailable in this environment).
2. **Live PostgreSQL & Groq API**: `NOT VERIFIED` (no external PostgreSQL server or live API key configured).
3. **Synthetic Benchmark Scope**: Phase 4's `73.03%`–`85.63%` token reductions and `100.00%` QA accuracy are measured on deterministic synthetic workloads (`benchmarks/datasets/*.json`), not universal real-world production guarantees.
4. **Estimated Tokenizer**: Uses `DeterministicTokenCounter` (`estimated`) because `tiktoken` is not installed.
