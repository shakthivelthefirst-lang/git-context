"""Health check router."""

from __future__ import annotations

from fastapi import APIRouter, Query

from backend.dependencies import open_engine, resolve_db_path
from backend.services.overview_service import list_available_sessions
from backend.services.settings_service import build_key_safe_settings

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
def get_health(
    db_path: str | None = Query(default=None, description="Optional SQLite DB path"),
) -> dict:
    resolved = resolve_db_path(db_path)
    try:
        engine = open_engine(resolved)
    except Exception as exc:
        return {
            "status": "degraded",
            "database_status": f"Unavailable ({type(exc).__name__})",
            "sqlite_path": resolved,
            "sessions": [],
            "offline_mode": True,
        }

    try:
        sessions = list_available_sessions(resolved)
        settings = build_key_safe_settings(engine, resolved)
        return {
            "status": "ok",
            "database_status": "Connected (SQLite)",
            "sqlite_path": resolved,
            "sessions": sessions,
            "offline_mode": settings["mode"]["offline_deterministic"],
        }
    finally:
        engine.close()
