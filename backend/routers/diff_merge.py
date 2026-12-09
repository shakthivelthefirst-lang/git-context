"""Diff and Merge workspace router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.dependencies import get_engine_dep, resolve_session
from backend.schemas.api import MergeExecuteRequest, MergePreviewRequest, to_jsonable
from backend.services.memory_service import compare_commits_safe
from backend.services.vcs_service import (
    compare_branches_ancestry,
    execute_merge_safe,
    preview_merge,
)
from gitcontext.engine import GitContextEngine

router = APIRouter(prefix="/api", tags=["diff-merge"])


@router.get("/diff/commits")
def diff_commits(
    base_commit_id: str = Query(..., min_length=4),
    target_commit_id: str = Query(..., min_length=4),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, _db_path = ctx
    diff, err = compare_commits_safe(engine, base_commit_id, target_commit_id)
    if err is not None or diff is None:
        raise HTTPException(status_code=400, detail=err or "Unable to compare commits.")
    return {"diff": to_jsonable(diff)}


@router.get("/diff/branches")
def diff_branches(
    branch_a: str = Query(..., min_length=1),
    branch_b: str = Query(..., min_length=1),
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    view = compare_branches_ancestry(engine, resolved_session, branch_a, branch_b)
    if view.error is not None:
        raise HTTPException(status_code=400, detail=view.error)
    return to_jsonable(view)


@router.post("/merge/preview")
def post_merge_preview(
    body: MergePreviewRequest,
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    preview = preview_merge(engine, resolved_session, body.source_branch, body.target_branch)
    if preview.error is not None:
        raise HTTPException(status_code=400, detail=preview.error)
    return to_jsonable(preview)


@router.post("/merge/execute")
def post_merge_execute(
    body: MergeExecuteRequest,
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    result, err = execute_merge_safe(
        engine,
        resolved_session,
        body.source_branch,
        body.target_branch,
        resolutions=body.resolutions,
        message=body.message,
    )
    if err is not None or result is None:
        raise HTTPException(status_code=400, detail=err or "Merge failed.")
    return {"result": to_jsonable(result)}
