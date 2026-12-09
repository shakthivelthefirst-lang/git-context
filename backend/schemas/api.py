"""Pydantic v2 request/response schemas for GitContext-AI FastAPI endpoints."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def to_jsonable(obj: Any) -> Any:
    """Recursively convert dataclasses, enums, and tuples to JSON-serializable primitives."""
    if isinstance(obj, Enum):
        return obj.value
    if is_dataclass(obj) and not isinstance(obj, type):
        return {k: to_jsonable(v) for k, v in asdict(obj).items()}
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [to_jsonable(item) for item in obj]
    return obj


class CreateBranchRequest(BaseModel):
    branch_name: str = Field(..., min_length=1, max_length=128)
    from_commit_id: str | None = None


class SwitchBranchRequest(BaseModel):
    branch_name: str = Field(..., min_length=1, max_length=128)


class RollbackRequest(BaseModel):
    target_commit_id: str = Field(..., min_length=4, max_length=128)
    new_branch_name: str | None = Field(default=None, max_length=128)


class MergePreviewRequest(BaseModel):
    source_branch: str = Field(..., min_length=1, max_length=128)
    target_branch: str = Field(..., min_length=1, max_length=128)


class MergeExecuteRequest(BaseModel):
    source_branch: str = Field(..., min_length=1, max_length=128)
    target_branch: str = Field(..., min_length=1, max_length=128)
    resolutions: dict[str, str] = Field(default_factory=dict)
    message: str = Field(default="", max_length=500)


class DemoRunRequest(BaseModel):
    scenario_id: str = Field(..., min_length=1, max_length=64)


class LocalBenchmarkRequest(BaseModel):
    num_commits: int = Field(default=50, ge=10, le=500)


class HealthResponse(BaseModel):
    status: str
    database_status: str
    sqlite_path: str
    sessions: list[str]
    offline_mode: bool
