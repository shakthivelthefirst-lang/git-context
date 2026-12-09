"""Key-safe Settings and About router."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.dependencies import get_engine_dep
from backend.services.settings_service import build_key_safe_settings
from gitcontext.engine import GitContextEngine

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_settings(
    ctx: tuple[GitContextEngine, str] = Depends(get_engine_dep),
) -> dict:
    engine, db_path = ctx
    return build_key_safe_settings(engine, db_path)
