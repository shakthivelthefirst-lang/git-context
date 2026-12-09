"""Memory Inspector router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.dependencies import get_engine_dep, resolve_session
from backend.schemas.api import to_jsonable
from backend.services.memory_service import (
    build_memory_snapshot,
    filter_items,
    reconstruct_commit_context,
)
from gitcontext.engine import GitContextEngine

router = APIRouter(prefix="/api/memory", tags=["memory"])


@router.get("")
def get_memory_snapshot(
    session_id: str | None = Query(default=None),
    query: str = Query(default=""),
    topic: str = Query(default="All"),
    commit_id: str = Query(default="All"),
    action: str = Query(default="All"),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    snapshot = build_memory_snapshot(engine, resolved_session)
    anchors = filter_items(snapshot.anchors, query=query, topic=topic, commit_id=commit_id)
    summaries = filter_items(snapshot.summaries, query=query, topic=topic, commit_id=commit_id)
    ephemera = filter_items(snapshot.ephemera, query=query, topic=topic, commit_id=commit_id)
    decisions = filter_items(
        snapshot.decisions,
        query=query,
        topic=topic,
        commit_id=commit_id,
        action=action,
    )
    return {
        "session_id": snapshot.session_id,
        "active_branch": snapshot.active_branch,
        "active_head_id": snapshot.active_head_id,
        "topics": snapshot.topics,
        "commits": to_jsonable(snapshot.commits),
        "anchors": to_jsonable(anchors),
        "summaries": to_jsonable(summaries),
        "ephemera": to_jsonable(ephemera),
        "decisions": to_jsonable(decisions),
    }


@router.get("/reconstruct")
def reconstruct_memory(
    commit_id: str = Query(..., min_length=4),
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    try:
        view = reconstruct_commit_context(engine, resolved_session, commit_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return to_jsonable(view)
