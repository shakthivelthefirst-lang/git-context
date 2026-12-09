"""Commits and DAG Explorer router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.dependencies import get_engine_dep, resolve_session
from backend.schemas.api import to_jsonable
from backend.services.dag_service import (
    build_dag_snapshot,
    compute_ancestors,
    compute_descendants,
    filter_dag_nodes,
)
from backend.services.memory_service import reconstruct_commit_context
from gitcontext.engine import GitContextEngine

router = APIRouter(prefix="/api/commits", tags=["commits"])


@router.get("")
def list_commits_dag(
    session_id: str | None = Query(default=None),
    branch: str = Query(default="All"),
    topic: str = Query(default="All"),
    hash_query: str = Query(default=""),
    date_start: str = Query(default=""),
    date_end: str = Query(default=""),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    snapshot = build_dag_snapshot(engine, resolved_session)
    filtered_nodes = filter_dag_nodes(
        snapshot,
        branch_filter=branch,
        topic_filter=topic,
        hash_query=hash_query,
        date_start=date_start,
        date_end=date_end,
    )
    filtered_ids = {n.commit.commit_id for n in filtered_nodes}
    filtered_edges = [
        e for e in snapshot.edges if e.parent_id in filtered_ids and e.child_id in filtered_ids
    ]
    return {
        "session_id": snapshot.session_id,
        "active_branch": snapshot.active_branch,
        "active_head_id": snapshot.active_head_id,
        "topics": snapshot.topics,
        "missing_parent_warnings": snapshot.missing_parent_warnings,
        "branches": to_jsonable(snapshot.branches),
        "nodes": to_jsonable(filtered_nodes),
        "edges": to_jsonable(filtered_edges),
        "total_nodes": len(snapshot.nodes),
    }


@router.get("/{commit_id}")
def get_commit_detail(
    commit_id: str,
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    snapshot = build_dag_snapshot(engine, resolved_session)
    node = snapshot.nodes_by_id.get(commit_id)
    if node is None:
        raise HTTPException(status_code=404, detail=f"Commit '{commit_id}' not found.")

    ancestors = sorted(compute_ancestors(commit_id, snapshot.nodes_by_id))
    descendants = sorted(compute_descendants(commit_id, snapshot.children_map))
    try:
        reconstructed = reconstruct_commit_context(engine, resolved_session, commit_id)
        reconstructed_payload = to_jsonable(reconstructed)
    except Exception as exc:
        reconstructed_payload = {"status": f"Unavailable: {exc}"}

    return {
        "node": to_jsonable(node),
        "ancestors": ancestors,
        "descendants": descendants,
        "reconstructed_context": reconstructed_payload,
    }
