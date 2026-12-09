"""Rollback and historical restart router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.dependencies import get_engine_dep, resolve_session
from backend.schemas.api import RollbackRequest, to_jsonable
from backend.services.vcs_service import execute_rollback_safe, preview_rollback
from gitcontext.engine import GitContextEngine

router = APIRouter(prefix="/api/rollback", tags=["rollback"])


@router.post("/preview")
def post_rollback_preview(
    body: RollbackRequest,
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    try:
        preview = preview_rollback(engine, resolved_session, body.target_commit_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return to_jsonable(preview)


@router.post("/execute")
def post_rollback_execute(
    body: RollbackRequest,
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    ptr, err = execute_rollback_safe(
        engine,
        resolved_session,
        body.target_commit_id,
        new_branch_name=body.new_branch_name,
    )
    if err is not None or ptr is None:
        raise HTTPException(status_code=400, detail=err or "Rollback failed.")
    return {
        "pointer": to_jsonable(ptr),
        "message": f"Rolled back '{ptr.active_branch}' to {ptr.active_commit_id[:12]}.",
    }
