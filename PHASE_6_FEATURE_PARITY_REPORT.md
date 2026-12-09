# GitContext-AI — Phase 6 Feature Parity Report

| Existing Streamlit Feature | React + FastAPI Equivalent | Backend Endpoint | Verification |
|---|---|---|---|
| Overview | `OverviewPage.tsx` (`/`) | `GET /api/overview` | Verified (`test_phase6_api.py`, `test_phase6_migration_parity.py`) |
| DAG Explorer | `DAGExplorerPage.tsx` (`/dag`) | `GET /api/commits`, `GET /api/commits/{id}` | Verified (`test_phase6_dag_api.py`, `test_phase6_migration_parity.py`) |
| Memory Inspector | `MemoryInspectorPage.tsx` (`/memory`) | `GET /api/memory`, `GET /api/memory/reconstruct` | Verified (`test_phase6_memory_api.py`, `test_phase6_migration_parity.py`) |
| Branch Manager | `BranchManagerPage.tsx` (`/branches`) | `GET/POST /api/branches`, `POST /api/branches/switch`, `POST /api/rollback/*` | Verified (`test_phase6_api.py`, `test_phase6_migration_parity.py`) |
| Diff & Merge | `DiffMergePage.tsx` (`/diff-merge`) | `GET /api/diff/*`, `POST /api/merge/*` | Verified (`test_phase6_api.py`, `test_phase6_migration_parity.py`) |
| Benchmark Results | `BenchmarksPage.tsx` (`/benchmarks`) | `GET /api/benchmarks`, `GET /api/benchmarks/csv/*` | Verified (`test_phase6_api.py`, `test_phase6_migration_parity.py`) |
| System Metrics | `SystemMetricsPage.tsx` (`/metrics`) | `GET /api/metrics`, `POST /api/metrics/benchmark-local` | Verified (`test_phase6_api.py`, `test_phase6_migration_parity.py`) |
| Demo Center | `DemoCenterPage.tsx` (`/demo`) | `GET /api/demo/status`, `POST /api/demo/run`, `POST /api/demo/reset` | Verified (`test_phase6_demo_api.py`, `test_phase6_migration_parity.py`) |
| Settings / About | `SettingsAboutPage.tsx` (`/settings`) | `GET /api/settings`, `GET /api/health` | Verified (`test_phase6_api_integrity.py`, `test_phase6_migration_parity.py`) |
