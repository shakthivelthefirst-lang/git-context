# GitContext-AI — Phase 6.1 Baseline Report

## 1. Pre-Optimization Baseline
- **Automated Test Suite**: `89 passed, 0 failed, 0 skipped` (`7.529s`).
- **Frontend Production Bundle**:
  - `dist/assets/index-Bd7v6Ceh.js`: `1,038.76 kB` uncompressed (`302.73 kB` gzipped) — single monolithic JS chunk triggering Vite's >500 kB warning.
  - `dist/assets/index-DItjzmal.css`: `33.87 kB` uncompressed (`6.55 kB` gzipped).
- **Runtime Performance (Phase 6 Acceptance)**:
  - Backend cold start: `2.404 s`
  - Initial frontend load: `1000.4 ms`
  - `GET /api/overview`: median `19.73 ms`, max `21.63 ms`
  - `GET /api/benchmarks`: median `5.59 ms`, max `6.10 ms`
  - `GET /api/settings`: median `7.64 ms`, max `8.20 ms`
- **Repository Hygiene**:
  - `11` `__pycache__/` directories present.
  - Empty `backend/tests/` directory (all tests live in `tests/`).
  - No root `README.md` yet.
  - `.gitignore` missing `frontend/node_modules/` and `frontend/dist/`.
