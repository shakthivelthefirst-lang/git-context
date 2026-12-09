"""Overview dashboard router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.dependencies import get_engine_dep, resolve_session
from backend.schemas.api import to_jsonable
from backend.services.overview_service import (
    build_overview_snapshot,
    list_available_sessions,
)
from gitcontext.engine import GitContextEngine

router = APIRouter(prefix="/api/overview", tags=["overview"])


@router.get("")
def get_overview(
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    snapshot = build_overview_snapshot(engine, resolved_session)
    payload = to_jsonable(snapshot)
    payload["available_sessions"] = list_available_sessions(db_path)
    payload["sqlite_path"] = db_path
    return payload
