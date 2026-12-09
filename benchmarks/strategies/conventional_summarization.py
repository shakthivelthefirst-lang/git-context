"""Baseline B: Conventional Summarization (rolling summary, no anchors or DAG)."""

from __future__ import annotations

import time

from benchmarks.datasets.generator import BenchmarkTurn
from benchmarks.strategies.base import StrategyOutput
from gitcontext.models import StreamRecord
from gitcontext.providers import ExtractiveSummarizer
from gitcontext.tokenizer import DeterministicTokenCounter


class ConventionalSummarizationStrategy:
    """
    Simulates conventional black-box rolling summarization: condenses older
    turns into a fixed-size summary buffer without Verbatim Anchor protection
    or DAG versioning.
    """

    name = "Conventional Summarization"

    def __init__(self, max_summary_chars: int = 180, keep_recent: int = 4) -> None:
        self._counter = DeterministicTokenCounter()
        self._summarizer = ExtractiveSummarizer(max_chars=max_summary_chars)
        self._keep_recent = keep_recent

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
        older = branch_turns[: max(0, len(branch_turns) - self._keep_recent)]
        recent = branch_turns[max(0, len(branch_turns) - self._keep_recent) :]

        # Rolling compression drops early instructions once compressed repeatedly
        rolling_chunks: list[str] = []
        for t in older:
            rec = StreamRecord(
                session_id=session_id, role=t.role, content=t.content, topic=t.topic
            )
            rolling_chunks.append(self._summarizer.summarize(rec))
        # Conventional rolling summary caps buffer to most recent condensed milestones
        capped_summary = " ".join(rolling_chunks[-3:])
        if len(capped_summary) > 420:
            capped_summary = capped_summary[-420:]

        recent_text = "\n".join(f"[{t.role}] {t.content}" for t in recent)
        full_text = f"## Rolling Summary\n{capped_summary}\n\n## Recent\n{recent_text}".strip()
        active_tokens = self._counter.count_tokens(full_text)
        summary_tokens = self._counter.count_tokens(capped_summary)
        latency_ms = (time.perf_counter() - t0) * 1000.0

        return StrategyOutput(
            strategy_name=self.name,
            session_id=session_id,
            branch=branch,
            active_context_text=full_text,
            original_tokens=orig_tokens,
            active_context_tokens=active_tokens,
            anchor_tokens=0,
            summary_tokens=summary_tokens,
            pruned_tokens=max(0, orig_tokens - active_tokens),
            reconstruction_tokens=active_tokens,
            counting_method=self._counter.counting_method,
            assembly_latency_ms=round(latency_ms, 3),
            lost_turns_count=max(0, len(older) - 3),
        )
