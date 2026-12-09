"""Read-only benchmark loader for persisted Phase 4 results."""

from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = PROJECT_ROOT / "benchmarks" / "results"


@functools.lru_cache(maxsize=2)
def _read_benchmark_json_cached(path_str: str, mtime_ns: int) -> dict[str, Any]:
    with Path(path_str).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_benchmark_results() -> dict[str, Any]:
    """Load persisted Phase 4 benchmark summary and CSV availability."""
    summary_path = RESULTS_DIR / "benchmark_summary.json"
    if not summary_path.exists():
        return {
            "available": False,
            "summary": None,
            "csv_files": [],
            "methodology": _methodology_disclosures(),
        }

    summary = _read_benchmark_json_cached(str(summary_path), summary_path.stat().st_mtime_ns)

    csv_files = [
        name
        for name in ("strategy_comparison.csv", "drift_recovery.csv", "scalability.csv")
        if (RESULTS_DIR / name).exists()
    ]
    return {
        "available": True,
        "summary": summary,
        "csv_files": csv_files,
        "methodology": _methodology_disclosures(),
    }


def load_benchmark_csv(filename: str) -> str | None:
    """Return raw CSV text for a whitelisted Phase 4 benchmark artifact."""
    allowed = {"strategy_comparison.csv", "drift_recovery.csv", "scalability.csv"}
    if filename not in allowed:
        return None
    target = RESULTS_DIR / filename
    if not target.exists():
        return None
    return target.read_text(encoding="utf-8")


def _methodology_disclosures() -> dict[str, Any]:
    return {
        "scope": "Deterministic synthetic benchmark workloads (small, medium, large) with fixed seeds.",
        "full_history_note": (
            "Full History shows negative token reduction (-9.90% to -6.98%) because "
            "wrapper formatting adds overhead without pruning or compression."
        ),
        "offline_note": (
            "Evaluated offline without external LLM APIs; deterministic rule-based "
            "classification and extractive/distilled summarization are used."
        ),
        "phase_3_6_note": (
            "Phase 3.6 storage deduplication optimizations were intentionally skipped; "
            "scalability metrics reflect standard SQLite snapshot persistence."
        ),
    }
