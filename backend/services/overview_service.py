"""Pure-Python data adapter connecting the UI to GitContextEngine."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any

from gitcontext.config import GitContextConfig
from gitcontext.engine import GitContextEngine
from gitcontext.models import MemoryClass
from gitcontext.storage import SQLiteStorageBackend


@dataclass(frozen=True)
class OverviewSnapshot:
    """Strongly typed snapshot of actual backend state for Overview Dashboard."""

    session_id: str
    is_empty: bool
    total_commits: int
    total_branches: int
    active_branch: str
    head_commit_short: str
    head_commit_full: str
    active_context_tokens: int
    original_context_tokens: int | None
    token_reduction_pct: float | None
    preserved_anchor_count: int
    distilled_summary_count: int
    pruned_ephemera_count: int
    commit_growth: list[dict[str, Any]]
    memory_distribution: dict[str, int]
    decision_distribution: dict[str, int]
    branch_activity: list[dict[str, Any]]
    recent_commits: list[dict[str, Any]]
    recent_arbiter_decisions: list[dict[str, Any]]
    system_health: dict[str, str]


def list_available_sessions(db_path: str) -> list[str]:
    """Return distinct session IDs present in SQLite, or [] if DB is empty/new."""
    try:
        conn = sqlite3.connect(db_path)
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        sessions: set[str] = set()
        if "original_records" in tables:
            sessions.update(
                r[0]
                for r in conn.execute("SELECT DISTINCT session_id FROM original_records").fetchall()
            )
        if "commits" in tables:
            sessions.update(
                r[0]
                for r in conn.execute("SELECT DISTINCT session_id FROM commits").fetchall()
            )
        conn.close()
        return sorted(sessions)
    except Exception:
        return []


def build_overview_snapshot(
    engine: GitContextEngine, session_id: str
) -> OverviewSnapshot:
    """Query GitContextEngine for real Overview metrics without fabricating values."""
    commits = engine.list_commits(session_id)
    branches = engine.storage.list_branches(session_id)
    active_ptr = engine.storage.get_active_pointer(session_id)
    decisions = engine.get_arbiter_decisions(session_id)

    active_branch = active_ptr.active_branch if active_ptr else "Not available"
    head_full = (
        active_ptr.active_commit_id
        if active_ptr and active_ptr.active_commit_id
        else ""
    )
    head_short = head_full[:10] if head_full else "Not available"

    active_window = engine.assemble_active_context(session_id)
    metrics = engine.get_token_metrics(session_id)

    is_empty = len(commits) == 0 and len(decisions) == 0

    orig_tokens: int | None = metrics.original_tokens if metrics.original_tokens > 0 else None
    reduction_pct: float | None = (
        metrics.reduction_percentage if metrics.original_tokens > 0 else None
    )

    # Counts from actual stored representations & decisions
    reps = engine.storage.get_representations(session_id)
    anchor_count = len(active_window.verbatim_anchors)
    summary_count = len(active_window.distilled_summaries)
    pruned_count = sum(
        1 for d in decisions if d.assigned_class == MemoryClass.PRUNED_EPHEMERA
    )

    # Commit growth series
    commit_growth = [
        {
            "index": idx + 1,
            "short_hash": c.commit_id[:8],
            "timestamp": c.timestamp,
            "topic": c.topic,
            "active_tokens": c.token_stats.get("final_active_tokens", 0),
        }
        for idx, c in enumerate(commits)
    ]

    memory_distribution = {
        "Verbatim Anchors": sum(
            1 for r in reps if r.memory_class == MemoryClass.VERBATIM_ANCHOR
        ),
        "Distilled Summaries": sum(
            1 for r in reps if r.memory_class == MemoryClass.DISTILLED_SUMMARY
        ),
        "Pruned Ephemera": pruned_count,
    }

    decision_distribution = {
        "KEEP": sum(1 for d in decisions if d.action.value == "KEEP"),
        "SUMMARIZE": sum(1 for d in decisions if d.action.value == "SUMMARIZE"),
        "DISCARD": sum(1 for d in decisions if d.action.value == "DISCARD"),
    }

    # Branch activity: count reachable commits per branch
    branch_activity: list[dict[str, Any]] = []
    for b in branches:
        count = 0
        if b.head_commit_id:
            try:
                count = len(engine.vcs.get_commit_history(b.head_commit_id))
            except Exception:
                count = 0
        branch_activity.append(
            {
                "branch": b.name,
                "commits": count,
                "head": b.head_commit_id[:8] if b.head_commit_id else "None",
                "active": b.name == active_branch,
            }
        )

    # Recent commits (newest first)
    branch_heads = {b.head_commit_id: b.name for b in branches if b.head_commit_id}
    recent_commits = [
        {
            "short_hash": c.commit_id[:10],
            "topic": c.topic,
            "branch": branch_heads.get(c.commit_id, active_branch if c.commit_id == head_full else "history"),
            "timestamp": c.timestamp,
            "parents": ", ".join(p[:8] for p in c.parent_commit_ids) if c.parent_commit_ids else "root",
            "active_tokens": c.token_stats.get("final_active_tokens", "Not available"),
        }
        for c in reversed(commits[-15:])
    ]

    recent_arbiter_decisions = [
        {
            "action": d.action.value,
            "class": d.assigned_class.value,
            "topic": d.topic,
            "tokens": f"{d.original_tokens} -> {d.resulting_tokens}",
            "reason": d.reason,
            "timestamp": d.timestamp[:19],
        }
        for d in reversed(decisions[-10:])
    ]

    # System health (clearly distinguish configured vs tested)
    try:
        dag_ok = engine.validate_dag(session_id) if commits else True
        dag_status = "PASS (Verified)" if dag_ok else "FAIL"
    except Exception as exc:
        dag_status = f"FAIL ({type(exc).__name__})"

    cfg: GitContextConfig = engine.config
    if cfg.llm_provider == "offline":
        llm_status = "offline (Active, tested)"
    elif cfg.llm_api_key:
        llm_status = f"{cfg.llm_provider} ({cfg.llm_model or 'default'}) — Configured, live API not verified in UI"
    else:
        llm_status = f"{cfg.llm_provider} — Missing API key (falling back to offline)"

    storage_name = type(engine.storage).__name__
    system_health = {
        "Storage Backend": storage_name,
        "Database Status": "Connected" if isinstance(engine.storage, SQLiteStorageBackend) else "Configured",
        "LLM Provider": llm_status,
        "Tokenizer Mode": getattr(engine.token_counter, "counting_method", "estimated"),
        "DAG Validation": dag_status,
    }

    return OverviewSnapshot(
        session_id=session_id,
        is_empty=is_empty,
        total_commits=len(commits),
        total_branches=len(branches),
        active_branch=active_branch,
        head_commit_short=head_short,
        head_commit_full=head_full or "Not available",
        active_context_tokens=active_window.total_tokens,
        original_context_tokens=orig_tokens,
        token_reduction_pct=reduction_pct,
        preserved_anchor_count=anchor_count,
        distilled_summary_count=summary_count,
        pruned_ephemera_count=pruned_count,
        commit_growth=commit_growth,
        memory_distribution=memory_distribution,
        decision_distribution=decision_distribution,
        branch_activity=branch_activity,
        recent_commits=recent_commits,
        recent_arbiter_decisions=recent_arbiter_decisions,
        system_health=system_health,
    )
