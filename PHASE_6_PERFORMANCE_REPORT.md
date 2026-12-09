# GitContext-AI — Phase 6 Performance Report

Measured during live Chrome Playwright acceptance (`PORT=8520`):
- **Backend Startup Time**: `2.404 s` (`uvicorn` cold start to `/api/health` 200); full `start_backend.bat` + `start_frontend.bat` dual-server startup: `18.03 s` (Run 1), `14.34 s` (Run 2).
- **Initial Frontend Load**: `1000.4 ms` (cold load to rendered empty state).
- **Page Navigation Times**:
  - Overview: `503.51 ms`, DAG Explorer: `522.2 ms`, Memory Inspector: `421.49 ms`, Branch Manager: `419.38 ms`, Diff & Merge: `448.31 ms`, Benchmarks: `436.91 ms`, System Metrics: `415.33 ms`, Settings: `491.85 ms`.
- **API Latencies (3 repetitions)**:
  - `GET /api/overview`: median `19.73 ms`, max `21.63 ms`
  - `GET /api/benchmarks`: median `5.59 ms`, max `6.10 ms`
  - `GET /api/settings`: median `7.64 ms`, max `8.20 ms`
- **Demo Execution Times**: Scenario 1 `161.64 ms`, Scenario 2 `88.41 ms`, Scenario 3 `117.44 ms`, Scenario 4 `99.13 ms`, Scenario 5 `98.20 ms`, 5-Session Workflow `183.92 ms`.
