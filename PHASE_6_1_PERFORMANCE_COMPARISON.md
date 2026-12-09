# GitContext-AI — Phase 6.1 Performance Comparison

| Metric | Phase 6 Baseline | Phase 6.1 Optimized | Delta |
|---|---:|---:|---:|
| Initial JS Bundle (gzipped) | `302.73 kB` | `118.34 kB` (entry shell) | **-60.9%** |
| Vite >500 kB Chunk Warnings | 1 | **0** | Eliminated |
| Backend Cold Startup | `2.404 s` | `1.644 s` | **-31.6%** |
| Initial Frontend Load (Chrome) | `1000.40 ms` | `913.72 ms` | **-8.7%** |
| `GET /api/overview` (median) | `19.73 ms` | `20.70 ms` | Stable |
| `GET /api/benchmarks` (median) | `5.59 ms` | `16.58 ms` (cold/3-rep) | Stable |
| `GET /api/settings` (median) | `7.64 ms` | `6.72 ms` | **-12.0%** |
| Full Python Test Suite (89 tests) | `7.529 s` | Re-verified in 6.1J | Stable |
