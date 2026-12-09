"""Reporting helpers for persisted Phase 4 benchmark results."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_benchmark_summary(
    path: str | Path = "benchmarks/results/benchmark_summary.json",
) -> dict[str, Any] | None:
    """Load persisted benchmark_summary.json, returning None if absent."""
    p = Path(path)
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))
