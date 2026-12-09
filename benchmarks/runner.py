"""Phase 4 reproducible benchmark runner exporting CSV and JSON results."""

from __future__ import annotations

import csv
import json
import platform
import statistics
import tempfile
import time
import tracemalloc
from dataclasses import asdict
from pathlib import Path
from typing import Any

from benchmarks.datasets.generator import (
    BenchmarkDataset,
    generate_dataset,
    load_dataset,
    load_workload_configs,
)
from benchmarks.metrics import (
    DriftScenarioResult,
    QualityMetrics,
    TokenEfficiencyMetrics,
    compute_token_efficiency,
    evaluate_answer_quality,
    evaluate_drift_and_recovery,
)
from benchmarks.strategies import (
    ConventionalSummarizationStrategy,
    FullHistoryStrategy,
    GitContextStrategy,
    StrategyOutput,
    TruncationStrategy,
)
from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord, utc_now_iso
from gitcontext.storage import SQLiteStorageBackend
from backend.services.vcs_service import execute_rollback_safe, preview_merge, switch_branch_safe


def _measure(fn, repeats: int = 3) -> tuple[float, float]:
    vals: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        vals.append((time.perf_counter() - t0) * 1000.0)
    return round(statistics.median(vals), 2), round(max(vals), 2)


def run_scalability_benchmarks(
    scales: tuple[int, ...] = (100, 500, 1000, 2000), repeats: int = 3
) -> list[dict[str, Any]]:
    """Measure isolated SQLite scalability across commit counts."""
    rows: list[dict[str, Any]] = []
    for n in scales:
        with tempfile.TemporaryDirectory() as tmpdir:
            db = Path(tmpdir) / f"bench_{n}.db"
            tracemalloc.start()
            e = GitContextEngine(storage=SQLiteStorageBackend(db))
            try:
                sid = f"scale-{n}"
                t0 = time.perf_counter()
                commits = []
                for i in range(n):
                    res = e.ingest(
                        StreamRecord(
                            session_id=sid,
                            role="assistant" if i else "user",
                            content="Always keep policy." if i == 0 else f"Milestone {i}: step ok.",
                            topic=f"t-{i % 4}",
                        )
                    )
                    commits.append(res.commit)
                commit_total_s = round(time.perf_counter() - t0, 3)

                e.create_branch(sid, "side", from_commit_id=commits[n // 2].commit_id)
                e.switch_branch(sid, "side")
                e.ingest(StreamRecord(session_id=sid, role="assistant", content="Side update.", topic="side"))
                e.switch_branch(sid, "main")

                asm_med, asm_max = _measure(lambda: e.assemble_active_context(sid), repeats)
                hist_med, hist_max = _measure(lambda: e.vcs.get_commit_history(commits[-1].commit_id), repeats)
                dag_med, dag_max = _measure(lambda: e.validate_dag(sid, force_full=True), repeats)
                sw_med, sw_max = _measure(
                    lambda: (switch_branch_safe(e, sid, "side"), switch_branch_safe(e, sid, "main")),
                    repeats,
                )
                diff_med, diff_max = _measure(
                    lambda: e.diff_commits(commits[0].commit_id, commits[-1].commit_id), repeats
                )
                mp_med, mp_max = _measure(lambda: preview_merge(e, sid, "side", "main"), repeats)
                rb_med, rb_max = _measure(
                    lambda: (
                        execute_rollback_safe(e, sid, commits[0].commit_id),
                        execute_rollback_safe(e, sid, commits[-1].commit_id),
                    ),
                    repeats,
                )
                rec_med, rec_max = _measure(lambda: e.reconstruct_at_commit(sid, commits[n // 2].commit_id), repeats)

                _, peak_bytes = tracemalloc.get_traced_memory()
                tracemalloc.stop()

                e.storage._conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
                db_mb = round(db.stat().st_size / (1024.0 * 1024.0), 3)

                rows.append(
                    {
                        "commits": n,
                        "db_size_mb": db_mb,
                        "peak_memory_mb": round(peak_bytes / (1024.0 * 1024.0), 2),
                        "commit_total_s": commit_total_s,
                        "commit_ms_per_commit": round((commit_total_s / n) * 1000.0, 2),
                        "assembly_med_ms": asm_med,
                        "assembly_max_ms": asm_max,
                        "history_med_ms": hist_med,
                        "history_max_ms": hist_max,
                        "dag_val_med_ms": dag_med,
                        "dag_val_max_ms": dag_max,
                        "switch_med_ms": sw_med,
                        "switch_max_ms": sw_max,
                        "diff_med_ms": diff_med,
                        "diff_max_ms": diff_max,
                        "merge_preview_med_ms": mp_med,
                        "merge_preview_max_ms": mp_max,
                        "rollback_med_ms": rb_med,
                        "rollback_max_ms": rb_max,
                        "reconstruct_med_ms": rec_med,
                        "reconstruct_max_ms": rec_max,
                    }
                )
            finally:
                if tracemalloc.is_tracing():
                    tracemalloc.stop()
                e.close()
    return rows


def run_all_benchmarks(
    output_dir: str | Path = "benchmarks/results",
    dataset_names: tuple[str, ...] = ("small", "medium", "large"),
    scalability_scales: tuple[int, ...] = (100, 500, 1000, 2000),
) -> dict[str, Any]:
    """Execute all 4 strategies, drift/recovery scenarios, and scalability benchmarks."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    configs = load_workload_configs()
    strategies = [
        FullHistoryStrategy(),
        ConventionalSummarizationStrategy(),
        TruncationStrategy(),
        GitContextStrategy(),
    ]

    comparison_rows: list[dict[str, Any]] = []
    for ds_name in dataset_names:
        ds_file = Path(f"benchmarks/datasets/{ds_name}.json")
        dataset: BenchmarkDataset = (
            load_dataset(ds_file) if ds_file.is_file() else generate_dataset(configs[ds_name])
        )

        # Group turns by session
        sessions = sorted({t.session_id for t in dataset.turns})
        for strat in strategies:
            outputs_by_key: dict[tuple[str, str], StrategyOutput] = {}
            all_outputs: list[StrategyOutput] = []

            for sid in sessions:
                s_turns = [t for t in dataset.turns if t.session_id == sid]
                branches = sorted({t.branch for t in s_turns})
                for br in branches:
                    out = strat.evaluate_session(
                        sid,
                        s_turns,
                        branch=br,
                        truncation_budget_tokens=dataset.config.truncation_budget_tokens,
                    )
                    outputs_by_key[(sid, br)] = out
                    if br == "main":
                        all_outputs.append(out)

            tok_m: TokenEfficiencyMetrics = compute_token_efficiency(ds_name, all_outputs)
            qual_m: QualityMetrics = evaluate_answer_quality(
                strat.name, ds_name, outputs_by_key, dataset.questions
            )
            merged_row = {**asdict(tok_m), **asdict(qual_m)}
            comparison_rows.append(merged_row)

    drift_rows = [asdict(r) for r in evaluate_drift_and_recovery()]
    scale_rows = run_scalability_benchmarks(scales=scalability_scales) if scalability_scales else []

    _write_csv(out_path / "strategy_comparison.csv", comparison_rows)
    _write_csv(out_path / "drift_recovery.csv", drift_rows)
    if scale_rows:
        _write_csv(out_path / "scalability.csv", scale_rows)

    summary = {
        "generated_at": utc_now_iso(),
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "counting_method": "estimated (DeterministicTokenCounter)",
        },
        "strategy_comparison": comparison_rows,
        "drift_recovery": drift_rows,
        "scalability": scale_rows,
    }
    (out_path / "benchmark_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    run_all_benchmarks()
