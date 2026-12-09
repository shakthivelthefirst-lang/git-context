# GitContext-AI — Phase 3.6 Performance Report

## 1. Benchmark Environment & Methodology
- **Environment**: Windows, Python 3.14.10, isolated temporary SQLite databases (`100`, `500`, `1,000`, `2,000` commits).
- **Protocol**: Setup time (sequential commit creation) is reported separately. Query/mutation operations were measured across **3 repetitions** per scale to report **median / maximum** timings in `ms`. History retrieval cleared `_commit_cache` before each repeat (cold-cache measurement); `validate_dag` ran with `force_full=True`; DB size was measured after `PRAGMA wal_checkpoint(TRUNCATE);`.

## 2. Before-and-After Comparison (Median Timings & Improvement %)

### A. SQLite Database Size & Commit Creation
| Commits | Baseline DB | Optimized DB | DB Reduction % | Baseline Commit | Optimized Commit | Commit Speedup % |
|---:|---:|---:|---:|---:|---:|---:|
| **100** | 0.86 MB | **0.29 MB** | **66.28%** | 0.87s | **0.05s** | **94.25%** |
| **500** | 14.25 MB | **1.26 MB** | **91.16%** | 5.12s | **0.33s** | **93.55%** |
| **1,000** | 54.18 MB | **2.66 MB** | **95.09%** | 12.15s | **0.93s** | **92.35%** |
| **2,000** | 211.36 MB | **6.27 MB** | **97.03%** | 32.37s | **4.85s** | **85.02%** |

### B. VCS Operations (Baseline Median vs. Optimized Median)
| Commits | History (Base → Opt, Imp%) | DAG Validation Full (Base → Opt, Imp%) | Branch Switch (Base → Opt, Imp%) | Diff (Base → Opt, Imp%) | Merge Preview (Base → Opt, Imp%) | Rollback (Base → Opt, Imp%) |
|---:|---:|---:|---:|---:|---:|---:|
| **100** | 23.4 → **1.9 ms** (91.88%) | 5.8 → **4.3 ms** (25.86%) | 3.5 → **0.0 ms** (>97%) | 1.1 → **0.1 ms** (90.91%) | 19.6 → **0.2 ms** (98.98%) | 4.3 → **0.1 ms** (97.67%) |
| **500** | 186.3 → **12.0 ms** (93.56%) | 145.8 → **65.4 ms** (55.14%) | 3.6 → **0.0 ms** (>97%) | 3.1 → **0.3 ms** (90.32%) | 136.6 → **0.7 ms** (99.49%) | 4.2 → **0.1 ms** (97.62%) |
| **1,000** | 507.3 → **31.4 ms** (93.81%) | 614.0 → **241.8 ms** (60.62%) | 3.6 → **0.0 ms** (>97%) | 7.8 → **0.7 ms** (91.03%) | 348.9 → **1.2 ms** (99.66%) | 4.4 → **0.1 ms** (97.73%) |
| **2,000** | 1,604.2 → **219.0 ms** (86.35%) | 2,416.4 → **1,634.9 ms** (32.34%) | 3.6 → **0.2 ms** (94.44%) | 12.7 → **2.6 ms** (79.53%) | 1,199.3 → **6.3 ms** (99.47%) | 5.7 → **0.3 ms** (94.74%) |

### C. Optimized Maximum Timings (ms)
| Commits | History Max | DAG Validation Max | Branch Switch Max | Diff Max | Merge Preview Max | Rollback Max |
|---:|---:|---:|---:|---:|---:|---:|
| **100** | 2.0 ms | 4.9 ms | 0.1 ms | 0.1 ms | 0.3 ms | 0.1 ms |
| **500** | 13.5 ms | 68.7 ms | 0.2 ms | 0.4 ms | 0.8 ms | 0.1 ms |
| **1,000** | 39.8 ms | 244.1 ms | 0.2 ms | 0.8 ms | 1.3 ms | 0.1 ms |
| **2,000** | 220.2 ms | 1,717.1 ms | 0.3 ms | 36.3 ms | 7.1 ms | 0.4 ms |

## 3. Trade-Offs & Notes
- **Checkpoint Interval (`K=100`)**: Bounding delta chains to at most 100 steps keeps cold `get_commit()` reconstruction fast (`O(100)`) while eliminating `O(N^2)` DB growth.
- **Full DAG Validation (`force_full=True`)**: Re-hashing all 2,000 reconstructed `ContextCommit` SHA-256 digests still takes ~`1.63s` when `force_full=True` is requested; cached repeat calls to `validate_dag()` return in `<1 ms` unless the session commit count or latest commit ID changes.
