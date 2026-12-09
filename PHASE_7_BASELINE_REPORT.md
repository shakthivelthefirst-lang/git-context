# GitContext-AI — Phase 7 Baseline Report

## 1. Verified Baseline State
- **Architecture**: Standalone React 18 + TypeScript + Vite (`frontend/`) + Python FastAPI (`backend/`) + Core GitContext-AI Engine (`gitcontext/`) + SQLite (`gitcontext.db` / isolated `data/demo_gitcontext.db`).
- **Tests**: `89/89` Python unit & integration tests passing (`5.328s`).
- **Frontend Build**: `tsc -b && vite build` passing (`118.34 kB` gzipped entry shell, 0 chunk warnings).
- **Browser Acceptance**: All 9 pages, 5 demo scenarios + 5-session TaskFlow workflow, and 4 responsive viewports verified in Google Chrome with 0 console/page/network errors.
- **Persisted Phase 4 Benchmarks**:
  - `small`: `73.03%` token reduction, `100.00%` exact-match & instruction retention
  - `medium`: `74.14%` token reduction, `100.00%` exact-match & instruction retention
  - `large`: `85.63%` token reduction, `100.00%` exact-match & instruction retention
  - Drift recovery: `4/4` scenarios passed.
- **License**: No `LICENSE` file configured in repository root.
