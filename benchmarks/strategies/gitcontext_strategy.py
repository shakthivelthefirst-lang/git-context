"""Strategy D: GitContext-AI DAG Memory Engine strategy."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

from benchmarks.datasets.generator import BenchmarkTurn
from benchmarks.strategies.base import StrategyOutput
from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class GitContextStrategy:
    name = "GitContext-AI"

    def evaluate_session(
        self,
        session_id: str,
        turns: list[BenchmarkTurn],
        branch: str = "main",
        truncation_budget_tokens: int = 300,
    ) -> StrategyOutput:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "bench_gc.db"
            engine = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                created_branches: set[str] = {"main"}
                turn_commits: dict[int, str] = {}

                for t in turns:
                    if t.branch not in created_branches:
                        from_cid = (
                            turn_commits.get(t.branch_from_turn)
                            if t.branch_from_turn is not None
                            else None
                        )
                        engine.create_branch(session_id, t.branch, from_commit_id=from_cid)
                        created_branches.add(t.branch)
                    if engine.get_active_pointer(session_id).active_branch != t.branch:
                        engine.switch_branch(session_id, t.branch)

                    res = engine.ingest(
                        StreamRecord(
                            session_id=session_id,
                            role=t.role,
                            content=t.content,
                            topic=t.topic,
                            metadata=t.metadata,
                        )
                    )
                    if res.commit is not None:
                        turn_commits[t.turn_index] = res.commit.commit_id

                if engine.get_active_pointer(session_id).active_branch != branch:
                    engine.switch_branch(session_id, branch)

                t0 = time.perf_counter()
                window = engine.assemble_active_context(session_id, branch=branch)
                rendered = window.render()
                latency_ms = (time.perf_counter() - t0) * 1000.0

                metrics = engine.get_token_metrics(session_id, branch=branch)
                integrity = engine.verify_anchor_integrity(session_id)

                return StrategyOutput(
                    strategy_name=self.name,
                    session_id=session_id,
                    branch=branch,
                    active_context_text=rendered,
                    original_tokens=metrics.original_tokens,
                    active_context_tokens=metrics.final_active_tokens,
                    anchor_tokens=metrics.retained_verbatim_tokens,
                    summary_tokens=metrics.distilled_summary_tokens + metrics.preserved_milestone_tokens,
                    pruned_tokens=metrics.pruned_tokens,
                    reconstruction_tokens=window.total_tokens,
                    counting_method=metrics.counting_method,
                    assembly_latency_ms=round(latency_ms, 3),
                    conflicts_detected=len(integrity.conflicts),
                )
            finally:
                engine.close()
