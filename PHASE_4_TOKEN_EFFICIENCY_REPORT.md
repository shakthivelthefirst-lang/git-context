# GitContext-AI — Phase 4 Token Efficiency Report

All counts use `DeterministicTokenCounter` (`counting_method="estimated"`).
Formula: `Token Reduction (%) = ((Original Tokens - Active Context Tokens) / Original Tokens) × 100`.

| Dataset | Strategy | Original Tokens | Active Tokens | Anchor Tokens | Summary Tokens | Pruned Tokens | Compression Ratio | Token Reduction % | Assembly Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **small** | Full History | 1,546 | 1,699 | 0 | 0 | 0 | 0.91x | -9.90% | 0.990 ms |
| **small** | Conventional Summarization | 1,546 | 262 | 0 | 142 | 1,284 | 5.90x | 83.05% | 1.172 ms |
| **small** | Truncation | 1,546 | 177 | 0 | 0 | 1,369 | 8.73x | 88.55% | 0.208 ms |
| **small** | **GitContext-AI** | 1,546 | **417** | 112 | 305 | 1,080 | **3.71x** | **73.03%** | **0.079 ms** |
| **medium** | Full History | 7,030 | 7,696 | 0 | 0 | 0 | 0.91x | -9.47% | 2.224 ms |
| **medium** | Conventional Summarization | 7,030 | 366 | 0 | 202 | 6,664 | 19.21x | 94.79% | 3.649 ms |
| **medium** | Truncation | 7,030 | 600 | 0 | 0 | 6,430 | 11.72x | 91.47% | 0.354 ms |
| **medium** | **GitContext-AI** | 7,030 | **1,818** | 396 | 1,422 | 5,040 | **3.87x** | **74.14%** | **0.127 ms** |
| **large** | Full History | 22,302 | 23,858 | 0 | 0 | 0 | 0.94x | -6.98% | 5.502 ms |
| **large** | Conventional Summarization | 22,302 | 324 | 0 | 160 | 21,978 | 68.83x | 98.55% | 12.578 ms |
| **large** | Truncation | 22,302 | 868 | 0 | 0 | 21,434 | 25.69x | 96.11% | 0.489 ms |
| **large** | **GitContext-AI** | 22,302 | **3,204** | 566 | 2,638 | 18,720 | **6.96x** | **85.63%** | **0.271 ms** |
