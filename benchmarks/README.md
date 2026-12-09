# GitContext-AI Phase 4 Benchmarks

Deterministic, reproducible evaluation suite comparing:
1. **Full History**
2. **Conventional Summarization**
3. **Truncation**
4. **GitContext-AI**

## Structure
- `config/workloads.json`: Workload definitions (`small`, `medium`, `large`) with fixed random seeds.
- `datasets/`: Deterministic synthetic conversation + QA datasets (`small.json`, `medium.json`, `large.json`).
- `strategies/`: Implementations of the 4 context-management strategies.
- `metrics.py`: Token efficiency, deterministic QA quality, and controlled drift/recovery evaluators.
- `runner.py`: Executes all benchmarks and exports raw CSV & JSON under `benchmarks/results/`.

## Run
```powershell
python -m benchmarks.runner
```
