# GitContext-AI — Phase 6 FastAPI Design

Base prefix: `/api` (with `/api/health` for readiness).

## Endpoints

| Router | Method & Path | Purpose |
|---|---|---|
| Health | `GET /api/health` | Backend, SQLite connection, and engine status |
| Overview | `GET /api/overview` | `OverviewSnapshot`, sessions list, recent commits, recent arbiter decisions |
| Commits / DAG | `GET /api/commits` | Full `DAGSnapshot` (nodes, edges, branches, head, filters) |
| Commits / DAG | `GET /api/commits/{commit_id}` | Single commit metadata + memory composition |
| Branches | `GET /api/branches` | Branch list, HEADs, reachable counts, divergence |
| Branches | `POST /api/branches` | Create new branch from commit (`name`, `from_commit_id`) |
| Branches | `POST /api/branches/switch` | Switch active branch (`branch_name`) |
| Memory | `GET /api/memory` | `MemorySnapshot` (anchors, summaries, ephemera, arbiter decisions) |
| Memory | `GET /api/memory/reconstruct` | Reconstruct context at historical `commit_id` |
| Diff | `GET /api/diff/commits` | Compare two commits (`base`, `target`) |
| Diff | `GET /api/diff/branches` | Compare two branches (`source`, `target`) |
| Merge | `POST /api/merge/preview` | Preview merge + detect conflicts (`source_branch`, `target_branch`) |
| Merge | `POST /api/merge/execute` | Execute two-parent merge with explicit conflict resolutions |
| Rollback | `POST /api/rollback/preview` | Preview rollback to `target_commit_id` |
| Rollback | `POST /api/rollback/execute` | Execute non-destructive rollback to `target_commit_id` |
| Benchmarks | `GET /api/benchmarks` | Load persisted Phase 4 `benchmark_summary.json` + CSVs |
| Metrics | `GET /api/metrics` | `SystemMetricsSnapshot` (tokens, storage, VCS, integrity) |
| Metrics | `POST /api/metrics/benchmark-local` | Run isolated local scalability micro-benchmark |
| Demo | `GET /api/demo/status` | Demo DB status and available scenarios |
| Demo | `POST /api/demo/run` | Run deterministic scenario (`scenario_id`) or 5-session `agent_workflow` |
| Demo | `POST /api/demo/reset` | Reset isolated `data/demo_gitcontext.db` |
| Settings | `GET /api/settings` | Key-safe config, provider availability flags, about metadata |

All endpoints accept optional `session_id` and `db_path` query parameters (defaulting to configured session/DB, while `/api/demo/*` always targets isolated `data/demo_gitcontext.db`).
