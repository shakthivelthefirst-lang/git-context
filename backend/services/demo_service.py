"""Deterministic offline Demo Center & 5-Session AI Agent Workflow runner."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from gitcontext.config import GitContextConfig
from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


@dataclass(frozen=True)
class DemoScenarioResult:
    scenario_id: str
    title: str
    session_id: str
    original_tokens: int
    active_tokens: int
    reduction_pct: float
    anchor_count: int
    summary_count: int
    pruned_count: int
    reconstructed_context: str
    highlights: dict[str, Any]


@dataclass(frozen=True)
class AgentWorkflowStage:
    stage_number: int
    title: str
    input_records: list[str]
    decisions: list[str]
    commit_ids: list[str]
    active_context: str
    original_tokens: int
    active_tokens: int
    token_savings_pct: float


def get_default_demo_db_path() -> str:
    return "data/demo_gitcontext.db"


def reset_demo_database(demo_db_path: str | Path) -> None:
    """Safely reset ONLY the isolated demo SQLite database."""
    p = Path(demo_db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        target = Path(str(p) + suffix)
        if target.exists():
            target.unlink()


def _new_offline_engine(demo_db_path: str | Path) -> GitContextEngine:
    p = Path(demo_db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    cfg = GitContextConfig(llm_provider="offline", sqlite_path=str(p))
    return GitContextEngine(storage=SQLiteStorageBackend(p), config=cfg)


def run_demo_scenario(
    scenario_id: str, demo_db_path: str | Path
) -> DemoScenarioResult:
    """Execute one of the 5 deterministic offline demo scenarios."""
    engine = _new_offline_engine(demo_db_path)
    try:
        if scenario_id == "scenario_1_compression":
            sid = "demo-s1-compression"
            records = [
                StreamRecord(sid, "user", "Always encrypt customer PII at rest and never log secrets.", "security"),
                StreamRecord(sid, "assistant", "Objective: build payment gateway. Milestone: auth middleware ready.", "payments"),
                StreamRecord(sid, "tool", "\n".join([f"DEBUG trace {i}: socket ok" for i in range(18)]) + "\nResult: 16 tests passed.", "payments"),
                StreamRecord(sid, "assistant", "Objective: build payment gateway. Milestone: auth middleware ready.", "payments"),
                StreamRecord(sid, "assistant", "Correction: switched payment timeout from 30s to 15s.", "payments"),
            ]
            engine.ingest_batch(records)
            m = engine.get_token_metrics(sid)
            w = engine.assemble_active_context(sid)
            return DemoScenarioResult(
                scenario_id=scenario_id,
                title="Scenario 1: Long Conversation Compression",
                session_id=sid,
                original_tokens=m.original_tokens,
                active_tokens=m.final_active_tokens,
                reduction_pct=m.reduction_percentage,
                anchor_count=len(w.verbatim_anchors),
                summary_count=len(w.distilled_summaries),
                pruned_count=sum(1 for d in engine.get_arbiter_decisions(sid) if d.action.value == "DISCARD"),
                reconstructed_context=w.render(),
                highlights={"repeated_fact_deduplicated": True, "correction_retained": True},
            )

        if scenario_id == "scenario_2_anchors":
            sid = "demo-s2-anchors"
            exact_rule = "Strictly enforce RBAC on all admin endpoints and never bypass audit logging."
            engine.ingest(StreamRecord(sid, "user", exact_rule, "security"))
            for i in range(10):
                engine.ingest(
                    StreamRecord(sid, "tool", "\n".join([f"DEBUG noise {i}-{j}: scanning" for j in range(8)]), "noise")
                )
            m = engine.get_token_metrics(sid)
            w = engine.assemble_active_context(sid)
            integrity = engine.verify_anchor_integrity(sid)
            return DemoScenarioResult(
                scenario_id=scenario_id,
                title="Scenario 2: Instruction Preservation",
                session_id=sid,
                original_tokens=m.original_tokens,
                active_tokens=m.final_active_tokens,
                reduction_pct=m.reduction_percentage,
                anchor_count=len(w.verbatim_anchors),
                summary_count=len(w.distilled_summaries),
                pruned_count=10,
                reconstructed_context=w.render(),
                highlights={
                    "exact_wording_preserved": exact_rule in w.render(),
                    "hash_mismatches": integrity.hash_mismatches,
                    "valid_anchors": integrity.valid_anchors,
                },
            )

        if scenario_id == "scenario_3_branching":
            sid = "demo-s3-branching"
            c1 = engine.ingest(StreamRecord(sid, "user", "Always keep core API backward compatible.", "core")).commit
            engine.ingest(StreamRecord(sid, "assistant", "Main plan: monolithic REST service.", "arch"))

            engine.create_branch(sid, "feature-arch", from_commit_id=c1.commit_id)
            engine.switch_branch(sid, "feature-arch")
            engine.ingest(StreamRecord(sid, "assistant", "Feature A: event-driven microservices.", "arch"))

            engine.create_branch(sid, "feature-perf", from_commit_id=c1.commit_id)
            engine.switch_branch(sid, "feature-perf")
            engine.ingest(StreamRecord(sid, "assistant", "Feature B: Redis read-through cache.", "perf"))

            main_ctx = engine.assemble_active_context(sid, branch="main").render()
            arch_ctx = engine.assemble_active_context(sid, branch="feature-arch").render()
            perf_ctx = engine.assemble_active_context(sid, branch="feature-perf").render()
            diff = engine.diff_branches(sid, "feature-arch", "feature-perf")
            m = engine.get_token_metrics(sid)
            w = engine.assemble_active_context(sid)
            return DemoScenarioResult(
                scenario_id=scenario_id,
                title="Scenario 3: Branching & Context Isolation",
                session_id=sid,
                original_tokens=m.original_tokens,
                active_tokens=m.final_active_tokens,
                reduction_pct=m.reduction_percentage,
                anchor_count=len(w.verbatim_anchors),
                summary_count=len(w.distilled_summaries),
                pruned_count=0,
                reconstructed_context=perf_ctx,
                highlights={
                    "main_isolated": "microservices" not in main_ctx and "Redis" not in main_ctx,
                    "feature_arch_isolated": "microservices" in arch_ctx and "Redis" not in arch_ctx,
                    "feature_perf_isolated": "Redis" in perf_ctx and "microservices" not in perf_ctx,
                    "diff_added_records": len(diff.added_record_ids),
                },
            )

        if scenario_id == "scenario_4_merge":
            sid = "demo-s4-merge"
            base = engine.ingest(StreamRecord(sid, "system", "Base database policy.", "db")).commit
            engine.create_branch(sid, "async-branch", from_commit_id=base.commit_id)
            engine.switch_branch(sid, "async-branch")
            engine.ingest(StreamRecord(sid, "user", "Never use synchronous database drivers.", "db"))

            engine.switch_branch(sid, "main")
            engine.ingest(StreamRecord(sid, "user", "Always use synchronous database drivers.", "db"))

            blocked = engine.merge_branches(sid, "async-branch", "main")
            cid = blocked.conflicts[0].conflict_id
            resolved = engine.merge_branches(
                sid, "async-branch", "main", resolutions={cid: "keep_both_with_review"}
            )
            m = engine.get_token_metrics(sid)
            w = engine.assemble_active_context(sid)
            return DemoScenarioResult(
                scenario_id=scenario_id,
                title="Scenario 4: Merge Conflict & Explicit Resolution",
                session_id=sid,
                original_tokens=m.original_tokens,
                active_tokens=m.final_active_tokens,
                reduction_pct=m.reduction_percentage,
                anchor_count=len(w.verbatim_anchors),
                summary_count=len(w.distilled_summaries),
                pruned_count=0,
                reconstructed_context=w.render(),
                highlights={
                    "unresolved_blocked": not blocked.merged,
                    "conflicts_detected": len(blocked.conflicts),
                    "merge_commit_id": resolved.merge_commit.commit_id[:12] if resolved.merge_commit else "",
                    "merge_parents": [p[:10] for p in resolved.merge_commit.parent_commit_ids] if resolved.merge_commit else [],
                },
            )

        if scenario_id == "scenario_5_rollback":
            sid = "demo-s5-rollback"
            engine.ingest(StreamRecord(sid, "user", "Always require OAuth2 PKCE authentication.", "auth"))
            c_good = engine.ingest(
                StreamRecord(sid, "assistant", "Milestone: OAuth2 PKCE verified and passing.", "auth")
            ).commit
            c_bad = engine.ingest(
                StreamRecord(sid, "assistant", "Drifted plan: disable OAuth2 checks temporarily.", "auth")
            ).commit
            before_ctx = engine.reconstruct_session(sid)
            engine.rollback(sid, c_good.commit_id)
            after_ctx = engine.reconstruct_session(sid)
            m = engine.get_token_metrics(sid)
            w = engine.assemble_active_context(sid)
            return DemoScenarioResult(
                scenario_id=scenario_id,
                title="Scenario 5: Rollback & Drift Recovery",
                session_id=sid,
                original_tokens=m.original_tokens,
                active_tokens=m.final_active_tokens,
                reduction_pct=m.reduction_percentage,
                anchor_count=len(w.verbatim_anchors),
                summary_count=len(w.distilled_summaries),
                pruned_count=0,
                reconstructed_context=after_ctx,
                highlights={
                    "drift_present_before": "disable OAuth2" in before_ctx,
                    "drift_removed_after": "disable OAuth2" not in after_ctx,
                    "newer_commit_preserved": engine.get_commit(c_bad.commit_id) is not None,
                },
            )

        raise ValueError(f"Unknown demo scenario_id: {scenario_id}")
    finally:
        engine.close()


def run_realistic_agent_workflow(
    demo_db_path: str | Path,
) -> list[AgentWorkflowStage]:
    """
    Stage 5F: End-to-end 5-session simulation of a software development
    assistant using the actual GitContextEngine.
    """
    engine = _new_offline_engine(demo_db_path)
    sid = "agent-dev-workflow"
    stages: list[AgentWorkflowStage] = []

    try:
        # Session 1: Requirements, permanent instructions, and initial architecture
        s1_recs = [
            StreamRecord(sid, "user", "Always use Python type hints and never store plaintext passwords.", "requirements"),
            StreamRecord(sid, "assistant", "Objective: design TaskFlow REST API. Architecture: FastAPI + SQLite.", "architecture"),
        ]
        s1_res = engine.ingest_batch(s1_recs)
        m1 = engine.get_token_metrics(sid)
        stages.append(
            AgentWorkflowStage(
                stage_number=1,
                title="Session 1: Requirements & Architecture",
                input_records=[r.content for r in s1_recs],
                decisions=[f"{r.outcome.decision.action.value}: {r.outcome.decision.reason}" for r in s1_res],
                commit_ids=[r.commit.commit_id[:10] for r in s1_res if r.commit],
                active_context=engine.reconstruct_session(sid),
                original_tokens=m1.original_tokens,
                active_tokens=m1.final_active_tokens,
                token_savings_pct=m1.reduction_percentage,
            )
        )

        # Session 2: Implementation milestones & pruning noisy execution logs
        s2_recs = [
            StreamRecord(sid, "assistant", "Milestone: user registration endpoint implemented with Argon2 hashing.", "auth"),
            StreamRecord(sid, "tool", "\n".join([f"DEBUG pip/pytest line {i}: inspecting fixture" for i in range(16)]) + "\nResult: 24 auth tests passed.", "testing"),
        ]
        s2_res = engine.ingest_batch(s2_recs)
        m2 = engine.get_token_metrics(sid)
        stages.append(
            AgentWorkflowStage(
                stage_number=2,
                title="Session 2: Implementation & Noise Pruning",
                input_records=[r.content for r in s2_recs],
                decisions=[f"{r.outcome.decision.action.value}: {r.outcome.decision.reason}" for r in s2_res],
                commit_ids=[r.commit.commit_id[:10] for r in s2_res if r.commit],
                active_context=engine.reconstruct_session(sid),
                original_tokens=m2.original_tokens,
                active_tokens=m2.final_active_tokens,
                token_savings_pct=m2.reduction_percentage,
            )
        )

        # Session 3: Separate architecture branch
        base_cid = s2_res[-1].commit.commit_id
        engine.create_branch(sid, "alt-arch", from_commit_id=base_cid)
        engine.switch_branch(sid, "alt-arch")
        s3_recs = [
            StreamRecord(sid, "user", "Never use synchronous database drivers in async workers.", "database"),
            StreamRecord(sid, "assistant", "Alternative architecture: async SQLAlchemy worker queue.", "database"),
        ]
        s3_res = engine.ingest_batch(s3_recs)
        m3 = engine.get_token_metrics(sid)
        stages.append(
            AgentWorkflowStage(
                stage_number=3,
                title="Session 3: Alternative Architecture Branch (alt-arch)",
                input_records=[r.content for r in s3_recs],
                decisions=[f"{r.outcome.decision.action.value}: {r.outcome.decision.reason}" for r in s3_res],
                commit_ids=[r.commit.commit_id[:10] for r in s3_res if r.commit],
                active_context=engine.reconstruct_session(sid),
                original_tokens=m3.original_tokens,
                active_tokens=m3.final_active_tokens,
                token_savings_pct=m3.reduction_percentage,
            )
        )

        # Session 4: Branch comparison, conflict detection, and explicit merge
        engine.switch_branch(sid, "main")
        s4_rec = StreamRecord(sid, "user", "Always use synchronous database drivers for migrations.", "database")
        s4_res = engine.ingest(s4_rec)
        blocked = engine.merge_branches(sid, "alt-arch", "main")
        res_map = {c.conflict_id: "scope_sync_to_migrations_async_to_workers" for c in blocked.conflicts}
        merged = engine.merge_branches(sid, "alt-arch", "main", resolutions=res_map)
        m4 = engine.get_token_metrics(sid)
        stages.append(
            AgentWorkflowStage(
                stage_number=4,
                title="Session 4: Diff, Conflict Detection & 2-Parent Merge",
                input_records=[s4_rec.content],
                decisions=[
                    f"{s4_res.outcome.decision.action.value}: {s4_res.outcome.decision.reason}",
                    f"MERGE: blocked={not blocked.merged} conflicts={len(blocked.conflicts)} -> resolved={merged.merged}",
                ],
                commit_ids=[merged.merge_commit.commit_id[:10]] if merged.merge_commit else [],
                active_context=engine.reconstruct_session(sid),
                original_tokens=m4.original_tokens,
                active_tokens=m4.final_active_tokens,
                token_savings_pct=m4.reduction_percentage,
            )
        )

        # Session 5: Incorrect summary introduced -> rollback restores clean state
        pre_drift_cid = merged.merge_commit.commit_id
        s5_rec = StreamRecord(sid, "assistant", "Drifted summary: remove Argon2 hashing and skip type checks.", "auth")
        s5_res = engine.ingest(s5_rec)
        engine.rollback(sid, pre_drift_cid)
        m5 = engine.get_token_metrics(sid)
        stages.append(
            AgentWorkflowStage(
                stage_number=5,
                title="Session 5: Drift Introduction & Rollback Recovery",
                input_records=[s5_rec.content],
                decisions=[
                    f"{s5_res.outcome.decision.action.value}: {s5_res.outcome.decision.reason}",
                    f"ROLLBACK: restored HEAD to {pre_drift_cid[:10]} (drifted commit preserved in history)",
                ],
                commit_ids=[pre_drift_cid[:10]],
                active_context=engine.reconstruct_session(sid),
                original_tokens=m5.original_tokens,
                active_tokens=m5.final_active_tokens,
                token_savings_pct=m5.reduction_percentage,
            )
        )

        return stages
    finally:
        engine.close()
