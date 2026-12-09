# GitContext-AI — Phase 4 Performance & Scalability Report

Measured on isolated temporary SQLite databases (3 repetitions per query/mutation operation; `tracemalloc` active during the run).

| Commits | DB Size | Peak Traced RAM | Commit Setup | Assembly (med/max ms) | History (med/max ms) | DAG Validation Full (med/max ms)* | Switch (med/max ms) | Diff (med/max ms) | Merge Preview (med/max ms) | Rollback (med/max ms) | Reconstruct (med/max ms) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **100** | 0.297 MB | 0.76 MB | 0.730s | 0.74 / 0.74 | 1.07 / 1.41 | 156.68 / 158.35 | 1.38 / 1.47 | 1.76 / 4.56 | 3.27 / 4.45 | 0.98 / 1.24 | 0.48 / 0.65 |
| **500** | 1.266 MB | 8.68 MB | 7.418s | 2.39 / 2.63 | 8.18 / 10.57 | 2,430.40 / 2,584.08 | 0.14 / 0.31 | 2.54 / 4.15 | 2.65 / 2.90 | 0.23 / 0.35 | 0.95 / 1.12 |
| **1,000** | 2.691 MB | 29.51 MB | 13.039s | 6.67 / 6.94 | 14.75 / 15.38 | 10,781.40 / 15,453.83 | 0.85 / 1.14 | 23.78 / 23.85 | 24.54 / 25.17 | 1.56 / 2.45 | 5.51 / 5.87 |
| **2,000** | 6.316 MB | 107.89 MB | 29.681s | 2.66 / 4.41 | 6.63 / 8.37 | 15,913.25 / 16,044.83 | 0.24 / 0.48 | 15.26 / 49.19 | 18.45 / 18.55 | 0.33 / 0.74 | 3.76 / 4.41 |

*\*Note: `tracemalloc.start()` was active throughout this benchmark to capture `Peak Traced RAM`, which adds allocation-tracking overhead to `validate_dag(force_full=True)` (without `tracemalloc`, Phase 3.6 measured `1,634.9 ms` at 2,000 commits). All read/assembly/switch/diff/rollback operations remained under `50 ms` even at 2,000 commits.*
