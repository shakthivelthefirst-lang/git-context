"""Pure-Python data and safe VCS operation adapter for Stage 3D."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import (
    ActiveContextPointer,
    Branch,
    ContextCommit,
    ContextDiff,
    MemoryClass,
    MergeConflict,
    MergeResult,
    StreamRecord,
    TokenMetrics,
)
from gitcontext.storage import PostgresStorageBackend, SQLiteStorageBackend

_BRANCH_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,63}$")


@dataclass(frozen=True)
class BranchDetail:
    name: str
    head_commit_id: str | None
    head_short: str
    commit_count: int
    latest_timestamp: str
    is_active: bool
    ahead_of_main: int
    behind_main: int


@dataclass(frozen=True)
class BranchComparisonView:
    branch_a: str
    branch_b: str
    common_ancestor_id: str | None
    unique_to_a: list[str]
    unique_to_b: list[str]
    diff: ContextDiff | None
    error: str | None = None


@dataclass(frozen=True)
class RollbackPreview:
    current_branch: str
    current_head_id: str | None
    target_commit: ContextCommit
    current_active_tokens: int
    historical_active_tokens: int
    token_delta: int
    diff: ContextDiff | None


@dataclass(frozen=True)
class MergePreview:
    source_branch: str
    target_branch: str
    source_head_id: str
    target_head_id: str
    common_ancestor_id: str | None
    diff: ContextDiff | None
    conflicts: list[MergeConflict]
    error: str | None = None


@dataclass(frozen=True)
class SystemMetricsSnapshot:
    session_id: str
    is_empty: bool
    token_metrics: TokenMetrics
    memory_distribution: dict[str, int]
    total_commits: int
    total_branches: int
    merge_commits: int
    avg_commits_per_branch: float
    divergent_branches: int
    storage_backend: str
    db_size_bytes: int | None
    db_size_display: str
    representation_count: int
    db_health: str
    postgres_status: str
    llm_provider: str
    llm_model: str
    connectivity_status: str
    tokenizer_impl: str
    counting_mode: str


def build_branch_overview(
    engine: GitContextEngine, session_id: str
) -> list[BranchDetail]:
    """Return branch details including reachable counts and ahead/behind vs main."""
    branches = engine.storage.list_branches(session_id)
    ptr = engine.storage.get_active_pointer(session_id)
    active_branch = ptr.active_branch if ptr else "main"
    commits_by_id = {c.commit_id: c for c in engine.list_commits(session_id)}

    def _ancestors(head_id: str | None) -> set[str]:
        if not head_id or head_id not in commits_by_id:
            return set()
        return {c.commit_id for c in engine.vcs.get_commit_history(head_id)}

    main_branch = next((b for b in branches if b.name == "main"), None)
    main_set = _ancestors(main_branch.head_commit_id if main_branch else None)

    details: list[BranchDetail] = []
    for b in branches:
        b_set = _ancestors(b.head_commit_id)
        latest_ts = (
            commits_by_id[b.head_commit_id].timestamp
            if b.head_commit_id and b.head_commit_id in commits_by_id
            else "Not available"
        )
        details.append(
            BranchDetail(
                name=b.name,
                head_commit_id=b.head_commit_id,
                head_short=b.head_commit_id[:10] if b.head_commit_id else "None",
                commit_count=len(b_set),
                latest_timestamp=latest_ts,
                is_active=(b.name == active_branch),
                ahead_of_main=len(b_set - main_set) if main_branch else 0,
                behind_main=len(main_set - b_set) if main_branch else 0,
            )
        )
    return details


def create_branch_safe(
    engine: GitContextEngine,
    session_id: str,
    branch_name: str,
    from_commit_id: str | None,
) -> tuple[Branch | None, str | None]:
    """Validate branch name & starting commit, then create branch via backend."""
    clean = branch_name.strip()
    if not clean:
        return None, "Branch name cannot be empty."
    if not _BRANCH_NAME_RE.match(clean):
        return (
            None,
            "Branch name must start with alphanumeric and contain only letters, digits, '.', '_', '/', or '-'.",
        )
    try:
        br = engine.create_branch(session_id, clean, from_commit_id=from_commit_id)
        return br, None
    except Exception as exc:
        return None, str(exc)


def preview_branch_switch(
    engine: GitContextEngine, session_id: str, target_branch: str
) -> dict:
    """Return non-mutating preview info before switching branches."""
    ptr = engine.get_active_pointer(session_id)
    target = engine.storage.get_branch(session_id, target_branch)
    if target is None:
        raise ValueError(f"Branch '{target_branch}' not found.")
    window = engine.assemble_active_context(session_id, branch=target_branch)
    return {
        "current_branch": ptr.active_branch,
        "target_branch": target.name,
        "target_head": target.head_commit_id or "None",
        "target_active_tokens": window.total_tokens,
    }


def switch_branch_safe(
    engine: GitContextEngine, session_id: str, target_branch: str
) -> tuple[ActiveContextPointer | None, str | None]:
    try:
        ptr = engine.switch_branch(session_id, target_branch)
        return ptr, None
    except Exception as exc:
        return None, str(exc)


def compare_branches_ancestry(
    engine: GitContextEngine, session_id: str, branch_a: str, branch_b: str
) -> BranchComparisonView:
    b1 = engine.storage.get_branch(session_id, branch_a)
    b2 = engine.storage.get_branch(session_id, branch_b)
    if b1 is None or b2 is None:
        return BranchComparisonView(
            branch_a, branch_b, None, [], [], None, error="Both branches must exist."
        )
    if not b1.head_commit_id or not b2.head_commit_id:
        return BranchComparisonView(
            branch_a,
            branch_b,
            None,
            [],
            [],
            None,
            error="Both branches must have at least one commit to compare.",
        )
    lca = engine.vcs.find_common_ancestor(b1.head_commit_id, b2.head_commit_id)
    hist_a = {c.commit_id for c in engine.vcs.get_commit_history(b1.head_commit_id)}
    hist_b = {c.commit_id for c in engine.vcs.get_commit_history(b2.head_commit_id)}
    diff = engine.diff_branches(session_id, branch_a, branch_b)
    return BranchComparisonView(
        branch_a=branch_a,
        branch_b=branch_b,
        common_ancestor_id=lca,
        unique_to_a=sorted(hist_a - hist_b),
        unique_to_b=sorted(hist_b - hist_a),
        diff=diff,
    )


def preview_rollback(
    engine: GitContextEngine, session_id: str, target_commit_id: str
) -> RollbackPreview:
    """Compute non-mutating rollback preview including token and diff comparison."""
    ptr = engine.get_active_pointer(session_id)
    target_commit = engine.get_commit(target_commit_id)
    if target_commit is None or target_commit.session_id != session_id:
        raise ValueError(f"Commit '{target_commit_id}' not found in session '{session_id}'.")

    curr_window = engine.assemble_active_context(session_id)
    hist_window = engine.assemble_active_context(session_id, commit_id=target_commit_id)
    diff = (
        engine.diff_commits(ptr.active_commit_id, target_commit_id)
        if ptr.active_commit_id
        else None
    )
    return RollbackPreview(
        current_branch=ptr.active_branch,
        current_head_id=ptr.active_commit_id,
        target_commit=target_commit,
        current_active_tokens=curr_window.total_tokens,
        historical_active_tokens=hist_window.total_tokens,
        token_delta=hist_window.total_tokens - curr_window.total_tokens,
        diff=diff,
    )


def execute_rollback_safe(
    engine: GitContextEngine,
    session_id: str,
    target_commit_id: str,
    new_branch_name: str | None = None,
) -> tuple[ActiveContextPointer | None, str | None]:
    try:
        if new_branch_name and new_branch_name.strip():
            ptr = engine.restart_from_commit(
                session_id, target_commit_id, new_branch_name=new_branch_name.strip()
            )
        else:
            ptr = engine.rollback(session_id, target_commit_id)
        return ptr, None
    except Exception as exc:
        return None, str(exc)


def preview_merge(
    engine: GitContextEngine,
    session_id: str,
    source_branch: str,
    target_branch: str,
) -> MergePreview:
    """Non-destructively preview merge ancestor, diff, and conflicts without mutating DB."""
    if source_branch == target_branch:
        return MergePreview(
            source_branch,
            target_branch,
            "",
            "",
            None,
            None,
            [],
            error="Cannot merge a branch into itself.",
        )
    src = engine.storage.get_branch(session_id, source_branch)
    tgt = engine.storage.get_branch(session_id, target_branch)
    if src is None or tgt is None:
        return MergePreview(
            source_branch,
            target_branch,
            "",
            "",
            None,
            None,
            [],
            error="Both source and target branches must exist.",
        )
    if not src.head_commit_id or not tgt.head_commit_id:
        return MergePreview(
            source_branch,
            target_branch,
            src.head_commit_id or "",
            tgt.head_commit_id or "",
            None,
            None,
            [],
            error="Both branches must have at least one commit before merging.",
        )

    lca = engine.vcs.find_common_ancestor(src.head_commit_id, tgt.head_commit_id)
    if lca is None:
        return MergePreview(
            source_branch,
            target_branch,
            src.head_commit_id,
            tgt.head_commit_id,
            None,
            None,
            [],
            error=f"Branches '{source_branch}' and '{target_branch}' share no common ancestor.",
        )

    src_c = engine.get_commit(src.head_commit_id)
    tgt_c = engine.get_commit(tgt.head_commit_id)
    assert src_c is not None and tgt_c is not None

    src_anc = engine.storage.get_representations_by_ids(src_c.verbatim_anchor_ids)
    tgt_anc = engine.storage.get_representations_by_ids(tgt_c.verbatim_anchor_ids)
    src_sum = engine.storage.get_representations_by_ids(src_c.distilled_summary_ids)
    tgt_sum = engine.storage.get_representations_by_ids(tgt_c.distilled_summary_ids)

    conflicts = engine.vcs._detect_merge_conflicts(src_anc, tgt_anc, src_sum, tgt_sum)
    diff = engine.diff_branches(session_id, target_branch, source_branch)
    return MergePreview(
        source_branch=source_branch,
        target_branch=target_branch,
        source_head_id=src.head_commit_id,
        target_head_id=tgt.head_commit_id,
        common_ancestor_id=lca,
        diff=diff,
        conflicts=conflicts,
    )


def execute_merge_safe(
    engine: GitContextEngine,
    session_id: str,
    source_branch: str,
    target_branch: str,
    resolutions: dict[str, str] | None = None,
    message: str = "",
) -> tuple[MergeResult | None, str | None]:
    try:
        res = engine.merge_branches(
            session_id,
            source_branch,
            target_branch,
            resolutions=resolutions,
            message=message,
        )
        if res.merged:
            engine.validate_dag(session_id)
        return res, None
    except Exception as exc:
        return None, str(exc)


def build_system_metrics_snapshot(
    engine: GitContextEngine, session_id: str, db_path: str = ""
) -> SystemMetricsSnapshot:
    """Collect real observability metrics from backend storage without fabricating values."""
    commits = engine.list_commits(session_id)
    branches = engine.storage.list_branches(session_id)
    reps = engine.storage.get_representations(session_id)
    decisions = engine.get_arbiter_decisions(session_id)
    token_metrics = engine.get_token_metrics(session_id)

    is_empty = len(commits) == 0 and len(reps) == 0
    merge_commits = sum(1 for c in commits if c.is_merge)
    total_branches = len(branches)
    avg_per_branch = (
        round(len(commits) / total_branches, 2) if total_branches > 0 else 0.0
    )
    divergent_branches = max(0, total_branches - 1)

    mem_dist = {
        "Verbatim Anchors": sum(
            1 for r in reps if r.memory_class == MemoryClass.VERBATIM_ANCHOR
        ),
        "Distilled Summaries": sum(
            1 for r in reps if r.memory_class == MemoryClass.DISTILLED_SUMMARY
        ),
        "Pruned Ephemera": sum(
            1 for d in decisions if d.assigned_class == MemoryClass.PRUNED_EPHEMERA
        ),
    }

    db_size_bytes: int | None = None
    db_size_display = "Not available"
    if db_path and db_path != ":memory:":
        p = Path(db_path)
        if p.is_file():
            db_size_bytes = p.stat().st_size
            db_size_display = f"{db_size_bytes / 1024.0:.1f} KB ({db_size_bytes} bytes)"

    storage_name = type(engine.storage).__name__
    is_pg = isinstance(engine.storage, PostgresStorageBackend)
    pg_status = (
        "Connected"
        if is_pg
        else ("Configured (not active)" if engine.config.database_url else "Not configured (SQLite active)")
    )

    cfg = engine.config
    if cfg.llm_provider == "offline":
        conn_status = "Offline deterministic mode (Verified)"
    elif cfg.llm_api_key:
        conn_status = "Configured (Live connectivity not tested)"
    else:
        conn_status = "Configured without API key (Offline fallback active)"

    return SystemMetricsSnapshot(
        session_id=session_id,
        is_empty=is_empty,
        token_metrics=token_metrics,
        memory_distribution=mem_dist,
        total_commits=len(commits),
        total_branches=total_branches,
        merge_commits=merge_commits,
        avg_commits_per_branch=avg_per_branch,
        divergent_branches=divergent_branches,
        storage_backend=storage_name,
        db_size_bytes=db_size_bytes,
        db_size_display=db_size_display,
        representation_count=len(reps),
        db_health="Healthy" if isinstance(engine.storage, SQLiteStorageBackend) else "Configured",
        postgres_status=pg_status,
        llm_provider=cfg.llm_provider,
        llm_model=cfg.llm_model or "default",
        connectivity_status=conn_status,
        tokenizer_impl=type(engine.token_counter).__name__,
        counting_mode=token_metrics.counting_method,
    )


def run_isolated_local_benchmark(num_commits: int = 50) -> dict[str, float]:
    """Run an isolated in-memory benchmark without touching production storage."""
    bench_engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
    try:
        sid = "isolated-bench"
        t0 = time.perf_counter()
        commits = []
        for i in range(num_commits):
            res = bench_engine.ingest(
                StreamRecord(
                    session_id=sid,
                    role="assistant",
                    content=f"Milestone {i}: isolated benchmark step.",
                    topic=f"t-{i % 3}",
                )
            )
            commits.append(res.commit)
        t_commit = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        bench_engine.validate_dag(sid)
        t_dag = (time.perf_counter() - t0) * 1000.0

        bench_engine.create_branch(sid, "bench-side", from_commit_id=commits[0].commit_id)
        t0 = time.perf_counter()
        bench_engine.switch_branch(sid, "bench-side")
        t_switch = (time.perf_counter() - t0) * 1000.0

        bench_engine.ingest(
            StreamRecord(session_id=sid, role="assistant", content="Side branch.", topic="side")
        )
        bench_engine.switch_branch(sid, "main")

        t0 = time.perf_counter()
        bench_engine.assemble_active_context(sid)
        t_reconstruct = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        bench_engine.diff_commits(commits[0].commit_id, commits[-1].commit_id)
        t_diff = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        bench_engine.merge_branches(sid, "bench-side", "main")
        t_merge = (time.perf_counter() - t0) * 1000.0

        return {
            "commits_measured": float(num_commits),
            "commit_total_ms": round(t_commit, 2),
            "dag_validation_ms": round(t_dag, 2),
            "branch_switch_ms": round(t_switch, 2),
            "context_reconstruct_ms": round(t_reconstruct, 2),
            "commit_diff_ms": round(t_diff, 2),
            "branch_merge_ms": round(t_merge, 2),
        }
    finally:
        bench_engine.close()
