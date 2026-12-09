# GitContext-AI — Phase 6 Known Limitations

1. **Automated Browser DOM Interaction**: `NOT VERIFIED` — Playwright and `chrome_devtools` MCP are not installed in this environment; frontend rendering was verified via `tsc -b && vite build`, FastAPI SPA HTTP 200 checks, and OpenAPI/CORS integration tests.
2. **Live External Providers**: Live Groq API (`openai/gpt-oss-20b`), OpenRouter API, and external PostgreSQL server remain `NOT VERIFIED` in this offline environment.
3. **Chunk Size Warning**: Vite production build emits a standard bundle-size notice (>500 kB) for the combined React Flow + Recharts bundle.
4. **Windows Sandbox Loopback**: Running `starlette.testclient.TestClient` inside the restricted Windows sandbox blocks `asyncio.ProactorEventLoop._make_self_pipe()`; running normally on Windows host (or `BypassSandbox: true`) executes all 89 tests in `6.646s`.
