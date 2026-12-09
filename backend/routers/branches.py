"""Branch management router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.dependencies import get_engine_dep, resolve_session
from backend.schemas.api import CreateBranchRequest, SwitchBranchRequest, to_jsonable
from backend.services.vcs_service import (
    build_branch_overview,
    create_branch_safe,
    preview_branch_switch,
    switch_branch_safe,
)
from gitcontext.engine import GitContextEngine

router = APIRouter(prefix="/api/branches", tags=["branches"])


@router.get("")
def list_branches(
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    details = build_branch_overview(engine, resolved_session)
    return {
        "session_id": resolved_session,
        "branches": to_jsonable(details),
    }


@router.post("", status_code=201)
def create_branch(
    body: CreateBranchRequest,
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    branch, err = create_branch_safe(
        engine,
        resolved_session,
        body.branch_name,
        body.from_commit_id,
    )
    if err is not None or branch is None:
        raise HTTPException(status_code=400, detail=err or "Failed to create branch.")
    return {"branch": to_jsonable(branch), "message": f"Branch '{branch.name}' created."}


@router.get("/switch-preview")
def get_switch_preview(
    target_branch: str = Query(..., min_length=1),
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    preview = preview_branch_switch(engine, resolved_session, target_branch)
    if preview.get("error"):
        raise HTTPException(status_code=404, detail=preview["error"])
    return to_jsonable(preview)


@router.post("/switch")
def switch_branch(
    body: SwitchBranchRequest,
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    ptr, err = switch_branch_safe(engine, resolved_session, body.branch_name)
    if err is not None or ptr is None:
        raise HTTPException(status_code=400, detail=err or "Failed to switch branch.")
    return {
        "pointer": to_jsonable(ptr),
        "message": f"Switched active branch to '{ptr.active_branch}'.",
    }
