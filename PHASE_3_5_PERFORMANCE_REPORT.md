# GitContext-AI — Phase 3.5 Performance Report

## 1. Methodology & Environment
- **Environment**: Windows, Python 3.14.10, isolated temporary SQLite databases (`100`, `500`, `1,000`, `2,000` commits).
- **Protocol**: Commit creation setup is timed separately from query/mutation operations. All read/query/mutation operations were repeated **3 times** per scale to report **median** and **maximum** observed timings in milliseconds (`ms`).

## 2. Core Scalability Table (Median Timings)

| Commits | DB Size | History Median | DAG Validation Median | Diff Median | Merge Preview Median |
|---:|---:|---:|---:|---:|---:|
| 100 | 0.86 MB | 23.4 ms | 5.8 ms | 1.1 ms | 19.6 ms |
| 500 | 14.25 MB | 186.3 ms | 145.8 ms | 3.1 ms | 136.6 ms |
| 1,000 | 54.18 MB | 507.3 ms | 614.0 ms | 7.8 ms | 348.9 ms |
| 2,000 | 211.36 MB | 1,604.2 ms | 2,416.4 ms | 12.7 ms | 1,199.3 ms |

## 3. Complete Benchmark Results (Setup, Median & Maximum Timings)

| Commits | Commit Setup Total (ms/commit) | History (med / max) | DAG Validation (med / max) | Branch Switch (med / max) | Diff (med / max) | Merge Preview (med / max) | Rollback (med / max) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **100** | 0.87s (8.66 ms/c) | 23.4 / 23.6 ms | 5.8 / 5.9 ms | 3.5 / 5.3 ms | 1.1 / 1.3 ms | 19.6 / 20.5 ms | 4.3 / 5.8 ms |
| **500** | 5.12s (10.25 ms/c) | 186.3 / 187.1 ms | 145.8 / 146.9 ms | 3.6 / 5.8 ms | 3.1 / 3.7 ms | 136.6 / 136.8 ms | 4.2 / 7.0 ms |
| **1,000** | 12.15s (12.15 ms/c) | 507.3 / 510.4 ms | 614.0 / 634.1 ms | 3.6 / 5.8 ms | 7.8 / 7.8 ms | 348.9 / 350.9 ms | 4.4 / 7.8 ms |
| **2,000** | 32.37s (16.19 ms/c) | 1,604.2 / 1,660.2 ms | 2,416.4 / 2,459.6 ms | 3.6 / 7.1 ms | 12.7 / 14.2 ms | 1,199.3 / 1,200.9 ms | 5.7 / 7.6 ms |

*(UI adapter timings from `task-466`: Overview load median `52.7ms` @ 100, `556.2ms` @ 500, `1,869.3ms` @ 1,000, `6,390.0ms` @ 2,000; DAG prep+Plotly median `25.6ms` @ 100, `115.4ms` @ 500, `672.8ms` @ 1,000, `1,677.4ms` @ 2,000; Historical reconstruction median `0.7ms` @ 100, `1.7ms` @ 500, `6.1ms` @ 1,000, `6.3ms` @ 2,000.)*

## 4. Findings
- **Fixed**: `RecursionError` at ~1,000+ commits in `validate_dag()` and `get_commit_history()` resolved via iterative DFS; all 2,000-commit benchmarks completed with exit code `0`.
- **Remaining Bottleneck**: Cumulative snapshot lists per commit cause quadratic SQLite DB growth (`0.86 MB` → `211.36 MB`) and ~1.6s–2.4s history/validation scans at 2,000 commits, while branch switching (`3.6ms`), diff (`12.7ms`), reconstruction (`6.3ms`), and rollback (`5.7ms`) remain fast.
