"""Baseline C: Truncation strategy (retains most recent turns within token budget)."""

from __future__ import annotations

import time

from benchmarks.datasets.generator import BenchmarkTurn
from benchmarks.strategies.base import StrategyOutput
from gitcontext.tokenizer import DeterministicTokenCounter


class TruncationStrategy:
    name = "Truncation"

    def __init__(self) -> None:
        self._counter = DeterministicTokenCounter()

    def evaluate_session(
        self,
        session_id: str,
        turns: list[BenchmarkTurn],
        branch: str = "main",
        truncation_budget_tokens: int = 300,
    ) -> StrategyOutput:
        branch_turns = [t for t in turns if t.branch == branch or t.branch == "main"]
        orig_tokens = sum(self._counter.count_tokens(t.content) for t in branch_turns)

        t0 = time.perf_counter()
        kept_rev: list[str] = []
        used = 0
        for t in reversed(branch_turns):
            line = f"[{t.role}] ({t.topic}) {t.content}"
            tok = self._counter.count_tokens(line)
            if used + tok <= truncation_budget_tokens or not kept_rev:
                kept_rev.append(line)
                used += tok
            else:
                break
        kept = list(reversed(kept_rev))
        text = "\n".join(kept)
        active_tokens = self._counter.count_tokens(text)
        latency_ms = (time.perf_counter() - t0) * 1000.0

        return StrategyOutput(
            strategy_name=self.name,
            session_id=session_id,
            branch=branch,
            active_context_text=text,
            original_tokens=orig_tokens,
            active_context_tokens=active_tokens,
            anchor_tokens=0,
            summary_tokens=0,
            pruned_tokens=max(0, orig_tokens - active_tokens),
            reconstruction_tokens=active_tokens,
            counting_method=self._counter.counting_method,
            assembly_latency_ms=round(latency_ms, 3),
            lost_turns_count=max(0, len(branch_turns) - len(kept)),
        )
