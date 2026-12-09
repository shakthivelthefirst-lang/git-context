# GitContext-AI — Phase 3.7 Known Limitations

1. **Multi-Process Write Contention**: SQLite concurrency was tested across multiple threads and engine instances within one Python process; true multi-process high-rate write contention is bounded by SQLite's single-writer WAL lock.
2. **PostgreSQL Atomicity & Live Verification**: `PostgresStorageBackend` inherits `StorageBackend.save_commit_atomic()`'s default sequential calls and was not live-tested due to missing PostgreSQL/`psycopg` in this environment.
3. **Live Groq API & Browser DOM**: Still `NOT VERIFIED` due to missing API credentials and unavailable `chrome_devtools` MCP / Playwright.
4. **In-Memory `tracemalloc` Scope**: Peak memory (`0.70 MB`) was measured on a 152-commit workload; multi-thousand-commit in-memory `ContextCommit` reconstruction will scale linearly with commit count.
