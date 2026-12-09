"""FastAPI dependencies for database path resolution and engine lifecycle."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Generator

from fastapi import HTTPException, Query

from backend.services.demo_service import get_default_demo_db_path
from backend.services.overview_service import list_available_sessions
from gitcontext.config import GitContextConfig
from gitcontext.engine import GitContextEngine
from gitcontext.storage import SQLiteStorageBackend

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def resolve_db_path(db_path: str | None = None) -> str:
    """Resolve and validate SQLite database path without allowing unsafe traversal."""
    if db_path and db_path.strip():
        raw = db_path.strip()
    else:
        env_override = os.getenv("GITCONTEXT_DB_PATH")
        if env_override and env_override.strip():
            raw = env_override.strip()
        else:
            raw = GitContextConfig.from_env(".env").sqlite_path

    if "\x00" in raw or ".." in Path(raw).parts:
        raise HTTPException(status_code=400, detail="Invalid database path.")
    return raw


def resolve_demo_db_path() -> str:
    """Return isolated demo database path (never the working database)."""
    env_demo = os.getenv("GITCONTEXT_DEMO_DB_PATH")
    if env_demo and env_demo.strip():
        return env_demo.strip()
    return get_default_demo_db_path()


def open_engine(db_path: str) -> GitContextEngine:
    """Create a GitContextEngine bound to SQLiteStorageBackend."""
    cfg = GitContextConfig.from_env(".env")
    return GitContextEngine(storage=SQLiteStorageBackend(db_path), config=cfg)


def get_engine_dep(
    db_path: str | None = Query(default=None, description="Optional SQLite DB path"),
) -> Generator[tuple[GitContextEngine, str], None, None]:
    """Yield (engine, resolved_db_path) and always close storage on request exit."""
    resolved = resolve_db_path(db_path)
    engine = open_engine(resolved)
    try:
        yield engine, resolved
    finally:
        engine.close()


def resolve_session(db_path: str, session_id: str | None) -> str:
    """Pick explicit session_id, or first available session in DB, or 'default'."""
    if session_id and session_id.strip():
        return session_id.strip()
    sessions = list_available_sessions(db_path)
    return sessions[0] if sessions else "default"
