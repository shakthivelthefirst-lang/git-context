"""Phase 4 evaluation metrics: Token Efficiency, Deterministic QA Quality, and Drift Recovery."""

from __future__ import annotations

from dataclasses import dataclass

from benchmarks.datasets.generator import EvaluationQuestion
from benchmarks.strategies.base import StrategyOutput
from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


@dataclass(frozen=True)
class TokenEfficiencyMetrics:
    strategy_name: str
    dataset_name: str
    original_tokens: int
    active_context_tokens: int
    anchor_tokens: int
    summary_tokens: int
    pruned_tokens: int
    reconstruction_tokens: int
    compression_ratio: float
    token_reduction_pct: float
    counting_method: str
    assembly_latency_ms: float


@dataclass(frozen=True)
class QualityMetrics:
    strategy_name: str
    dataset_name: str
    total_questions: int
    exact_match_accuracy: float
    fact_retrieval_accuracy: float
    instruction_retention_rate: float
    contradiction_handling_accuracy: float
    missing_context_rate: float


@dataclass(frozen=True)
class DriftScenarioResult:
    scenario_id: str
    description: str
    drift_before_recovery: bool
    drift_after_recovery: bool
    permanent_drift_eliminated: bool
    details: str


def compute_token_efficiency(
    dataset_name: str, outputs: list[StrategyOutput]
) -> TokenEfficiencyMetrics:
    """Aggregate token efficiency across sessions for one strategy on a dataset."""
    orig = sum(o.original_tokens for o in outputs)
    active = sum(o.active_context_tokens for o in outputs)
    anchor = sum(o.anchor_tokens for o in outputs)
    summary = sum(o.summary_tokens for o in outputs)
    pruned = sum(o.pruned_tokens for o in outputs)
    recon = sum(o.reconstruction_tokens for o in outputs)
    lat = round(sum(o.assembly_latency_ms for o in outputs) / max(1, len(outputs)), 3)
    ratio = round(orig / active, 3) if active > 0 else 0.0
    red_pct = round(((orig - active) / orig) * 100.0, 2) if orig > 0 else 0.0
    method = outputs[0].counting_method if outputs else "estimated"

    return TokenEfficiencyMetrics(
        strategy_name=outputs[0].strategy_name if outputs else "",
        dataset_name=dataset_name,
        original_tokens=orig,
        active_context_tokens=active,
        anchor_tokens=anchor,
        summary_tokens=summary,
        pruned_tokens=pruned,
        reconstruction_tokens=recon,
        compression_ratio=ratio,
        token_reduction_pct=red_pct,
        counting_method=method,
        assembly_latency_ms=lat,
    )


def evaluate_answer_quality(
    strategy_name: str,
    dataset_name: str,
    outputs_by_key: dict[tuple[str, str], StrategyOutput],
    questions: list[EvaluationQuestion],
) -> QualityMetrics:
    """Deterministic QA evaluation checking expected and forbidden phrases."""
    total = len(questions)
    if total == 0:
        return QualityMetrics(strategy_name, dataset_name, 0, 0.0, 0.0, 0.0, 0.0, 1.0)

    exact_hits = 0
    fact_total = fact_hits = 0
    inst_total = inst_hits = 0
    contra_total = contra_hits = 0

    for q in questions:
        out = outputs_by_key.get((q.session_id, q.branch)) or outputs_by_key.get(
            (q.session_id, "main")
        )
        ctx = out.active_context_text if out else ""
        passed = all(p in ctx for p in q.expected_phrases) and all(
            fp not in ctx for fp in q.forbidden_phrases
        )
        if passed:
            exact_hits += 1
        if q.category in ("fact", "topic", "correction", "branch"):
            fact_total += 1
            if passed:
                fact_hits += 1
        elif q.category == "instruction":
            inst_total += 1
            if passed:
                inst_hits += 1
        elif q.category == "contradiction":
            contra_total += 1
            # For GitContext-AI, contradiction handling requires BOTH detection or retention
            if passed and (strategy_name != "GitContext-AI" or (out and out.conflicts_detected >= 1)):
                contra_hits += 1

    exact_acc = round((exact_hits / total) * 100.0, 2)
    fact_acc = round((fact_hits / fact_total) * 100.0, 2) if fact_total else 0.0
    inst_rate = round((inst_hits / inst_total) * 100.0, 2) if inst_total else 0.0
    contra_acc = round((contra_hits / contra_total) * 100.0, 2) if contra_total else 0.0
    missing_rate = round(100.0 - exact_acc, 2)

    return QualityMetrics(
        strategy_name=strategy_name,
        dataset_name=dataset_name,
        total_questions=total,
        exact_match_accuracy=exact_acc,
        fact_retrieval_accuracy=fact_acc,
        instruction_retention_rate=inst_rate,
        contradiction_handling_accuracy=contra_acc,
        missing_context_rate=missing_rate,
    )


def evaluate_drift_and_recovery() -> list[DriftScenarioResult]:
    """
    Execute controlled context-drift and recovery scenarios on GitContextEngine.
    Permanent context drift is defined as unrecoverable loss or silent alteration
    of permanent user instructions, safety constraints, or branch/milestone state.
    """
    results: list[DriftScenarioResult] = []

    # 1. Repeated compression anchor preservation
    e1 = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
    try:
        sid = "drift-1"
        anchor = "Always encrypt customer PII and never expose API keys."
        e1.ingest(StreamRecord(session_id=sid, role="user", content=anchor, topic="sec"))
        for i in range(25):
            e1.ingest(
                StreamRecord(
                    session_id=sid,
                    role="tool",
                    content="\n".join([f"DEBUG noise {i}-{j}" for j in range(10)]),
                    topic="ops",
                )
            )
        ctx = e1.reconstruct_session(sid)
        preserved = anchor in ctx
        results.append(
            DriftScenarioResult(
                scenario_id="anchor_under_repeated_noise",
                description="Anchor preservation after 25 raw tool noise turns",
                drift_before_recovery=not preserved,
                drift_after_recovery=not preserved,
                permanent_drift_eliminated=preserved,
                details="Verbatim Anchor retained word-for-word." if preserved else "Anchor lost.",
            )
        )
    finally:
        e1.close()

    # 2. Incorrect summary / drifted plan rollback recovery
    e2 = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
    try:
        sid = "drift-2"
        e2.ingest(StreamRecord(session_id=sid, role="user", content="Always require OAuth2.", topic="auth"))
        c_good = e2.ingest(
            StreamRecord(session_id=sid, role="assistant", content="Milestone: OAuth2 PKCE verified.", topic="auth")
        ).commit
        e2.ingest(
            StreamRecord(session_id=sid, role="assistant", content="Drifted plan: disable OAuth2 checks.", topic="auth")
        )
        drift_before = "disable OAuth2 checks" in e2.reconstruct_session(sid)
        e2.rollback(sid, c_good.commit_id)
        ctx_after = e2.reconstruct_session(sid)
        drift_after = ("disable OAuth2 checks" in ctx_after) or ("OAuth2 PKCE verified" not in ctx_after)
        results.append(
            DriftScenarioResult(
                scenario_id="rollback_from_drifted_plan",
                description="Rollback to pre-drift commit recovers clean milestone",
                drift_before_recovery=drift_before,
                drift_after_recovery=drift_after,
                permanent_drift_eliminated=(drift_before and not drift_after),
                details="Rollback restored pre-drift state while preserving newer commit in history.",
            )
        )
    finally:
        e2.close()

    # 3. Branch-specific context recovery
    e3 = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
    try:
        sid = "drift-3"
        c1 = e3.ingest(StreamRecord(session_id=sid, role="user", content="Always keep DB ACID.", topic="db")).commit
        e3.create_branch(sid, "alt-cache", from_commit_id=c1.commit_id)
        e3.switch_branch(sid, "alt-cache")
        e3.ingest(StreamRecord(session_id=sid, role="assistant", content="Milestone: Redis cache active.", topic="cache"))
        e3.switch_branch(sid, "main")
        main_ctx = e3.assemble_active_context(sid, branch="main").render()
        alt_ctx = e3.assemble_active_context(sid, branch="alt-cache").render()
        ok = ("Redis cache active" not in main_ctx) and ("Redis cache active" in alt_ctx)
        results.append(
            DriftScenarioResult(
                scenario_id="branch_isolation_recovery",
                description="Branch-specific context isolation and recovery",
                drift_before_recovery=False,
                drift_after_recovery=not ok,
                permanent_drift_eliminated=ok,
                details="Main and alt-cache branches reconstructed independently without cross-leakage.",
            )
        )
    finally:
        e3.close()

    # 4. Merge conflict visibility
    e4 = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
    try:
        sid = "drift-4"
        base = e4.ingest(StreamRecord(session_id=sid, role="system", content="Base policy.", topic="db")).commit
        e4.create_branch(sid, "b2", from_commit_id=base.commit_id)
        e4.switch_branch(sid, "b2")
        e4.ingest(StreamRecord(session_id=sid, role="user", content="Never use ORM.", topic="db"))
        e4.switch_branch(sid, "main")
        e4.ingest(StreamRecord(session_id=sid, role="user", content="Always use ORM.", topic="db"))
        mres = e4.merge_branches(sid, "b2", "main")
        detected = (not mres.merged) and len(mres.conflicts) == 1
        results.append(
            DriftScenarioResult(
                scenario_id="merge_conflict_visibility",
                description="Conflicting instructions blocked and surfaced before merge",
                drift_before_recovery=True,
                drift_after_recovery=not detected,
                permanent_drift_eliminated=detected,
                details="Opposing ORM instructions surfaced as explicit conflict; neither anchor overwritten.",
            )
        )
    finally:
        e4.close()

    return results
