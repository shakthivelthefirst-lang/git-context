"""Base protocol and output model for Phase 4 context-management strategies."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from benchmarks.datasets.generator import BenchmarkTurn


@dataclass(frozen=True)
class StrategyOutput:
    """Normalized output produced by any context-management strategy."""

    strategy_name: str
    session_id: str
    branch: str
    active_context_text: str
    original_tokens: int
    active_context_tokens: int
    anchor_tokens: int
    summary_tokens: int
    pruned_tokens: int
    reconstruction_tokens: int
    counting_method: str
    assembly_latency_ms: float
    conflicts_detected: int = 0
    lost_turns_count: int = 0
    extra_metadata: dict[str, Any] = field(default_factory=dict)


class ContextStrategy(Protocol):
    """Unified interface for all four comparison baselines."""

    name: str

    def evaluate_session(
        self,
        session_id: str,
        turns: list[BenchmarkTurn],
        branch: str = "main",
        truncation_budget_tokens: int = 300,
    ) -> StrategyOutput:
        ...
