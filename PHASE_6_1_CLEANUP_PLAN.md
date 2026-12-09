# GitContext-AI — Phase 6.1 Cleanup Plan

1. **Stage 6.1B**: Remove reproducible `__pycache__/` directories and empty `backend/tests/` directory; preserve all `gitcontext/`, `backend/`, `frontend/`, `benchmarks/`, `tests/`, `reports/`, `PHASE_*.md`, `.env*`, `gitcontext.db`, and `.bat` launchers.
2. **Stage 6.1C**: Implement `React.lazy` + `Suspense` route-based code splitting for all 9 pages + Vite `manualChunks` for `react-vendor`, `xyflow`, `recharts`, and `motion` + `ErrorBoundary` + retryable API defaults.
3. **Stage 6.1D–6.1E**: Memoize React Flow node/edge transforms & Memory Inspector filtering; verify backend `overview`, `commits`, and `benchmarks` caching/response efficiency without breaking live SQLite consistency.
4. **Stage 6.1F**: Audit `requirements.txt` and `frontend/package.json` + `package-lock.json`; update `.gitignore` for `frontend/node_modules/` and `frontend/dist/`.
5. **Stage 6.1G–6.1H**: Create comprehensive root `README.md`, verify `PROJECT_SETUP.md`, `PROJECT_ARCHITECTURE.md`, `DEMO_GUIDE.md`, `JUDGE_PRESENTATION_GUIDE.md`, and complete security/release hygiene audit.
6. **Stage 6.1I–6.1J**: Run full 89-test regression suite, `npm run build`, real Chrome Playwright acceptance, SQLite `PRAGMA` checks, and final clean audit.
