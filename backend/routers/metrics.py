"""System metrics router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.dependencies import get_engine_dep, resolve_session
from backend.schemas.api import LocalBenchmarkRequest, to_jsonable
from backend.services.vcs_service import (
    build_system_metrics_snapshot,
    run_isolated_local_benchmark,
)
from gitcontext.engine import GitContextEngine

router = APIRouter(prefix="/api/metrics", tags=["metrics"])


@router.get("")
def get_system_metrics(
    session_id: str | None = Query(default=None),
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    resolved_session = resolve_session(db_path, session_id)
    snapshot = build_system_metrics_snapshot(engine, resolved_session, db_path=db_path)
    return to_jsonable(snapshot)


@router.post("/benchmark-local")
def post_local_benchmark(body: LocalBenchmarkRequest) -> dict:
    results = run_isolated_local_benchmark(num_commits=body.num_commits)
    return {"num_commits": body.num_commits, "results": results}
