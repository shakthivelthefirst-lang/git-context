# GitContext-AI — Phase 3.6 Known Limitations

1. **PostgreSQL Delta Storage**: Checkpoint+delta commit storage (`storage_mode`, `delta_json`) and WAL optimizations were implemented and verified on `SQLiteStorageBackend`; `PostgresStorageBackend` retains full-snapshot `commits` storage and was not live-tested due to missing PostgreSQL/`psycopg` in this environment.
2. **In-Memory Commit Objects**: Reconstructed `ContextCommit` objects in Python still materialize full `record_ids`/`summary_ids`/`decision_ids` lists in RAM for `verify_hash()` compatibility, which contributes to `1.63s` `force_full=True` `validate_dag()` time at 2,000 commits.
3. **Browser DOM & Live Groq API**: Still unverified due to unavailable `chrome_devtools` MCP / Playwright and unconfigured API credentials.
