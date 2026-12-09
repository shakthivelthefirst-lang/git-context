# GitContext-AI — Phase 3.5 Known Limitations

1. **Automated Browser DOM Testing**: Playwright and `chrome_devtools` MCP are not available in this environment, so interactive browser DOM click/viewport checks are **NOT VERIFIED** (only live HTTP `200` server startup and bare-mode/unit tests ran).
2. **Live PostgreSQL Execution**: `PostgresStorageBackend` is implemented and inspected, but **NOT VERIFIED** against a live PostgreSQL server (no local server or `psycopg` installed).
3. **Live Groq API Connectivity**: `LLMProviderAdapter` (`openai/gpt-oss-20b`) is **NOT VERIFIED** against live Groq endpoints (no `LLM_API_KEY` / `GROQ_API_KEY` in `.env`; mocked HTTP tests pass).
4. **Quadratic Commit Snapshot Storage**: Storing cumulative `record_ids`/`summary_ids`/`decision_ids` per commit yields `211.35 MB` SQLite size and `6.39s` Overview load at 2,000 commits.
5. **Streamlit `AppTest` in Sandbox**: `streamlit.testing.v1.AppTest` hangs in this Windows/Python 3.14 sandbox when accessing user-profile `.streamlit/credentials.toml`.
6. **Rule-Based Conflict Heuristic**: Opposing-directive detection uses regex polarity patterns (`always`/`must` vs `never`/`do not`) and may miss subtle semantic contradictions without an LLM.
