"""Demo Center router using strictly isolated demo SQLite storage."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException

from backend.dependencies import resolve_demo_db_path
from backend.schemas.api import DemoRunRequest, to_jsonable
from backend.services.demo_service import (
    reset_demo_database,
    run_demo_scenario,
    run_realistic_agent_workflow,
)

router = APIRouter(prefix="/api/demo", tags=["demo"])

SCENARIO_CATALOG = [
    {
        "id": "scenario_1_compression",
        "title": "Scenario 1: Long Conversation Compression",
        "description": "Multi-session conversation compression preserving anchors while pruning noise.",
    },
    {
        "id": "scenario_2_anchors",
        "title": "Scenario 2: Instruction Preservation",
        "description": "Verifies permanent Verbatim Anchors survive repeated summarization with exact wording.",
    },
    {
        "id": "scenario_3_branching",
        "title": "Scenario 3: Branching and Context Isolation",
        "description": "Creates parallel branches and proves branch-specific memory never leaks.",
    },
    {
        "id": "scenario_4_merge",
        "title": "Scenario 4: Merge Conflict and Resolution",
        "description": "Detects conflicting Verbatim Anchors and creates an explicit two-parent merge commit.",
    },
    {
        "id": "scenario_5_rollback",
        "title": "Scenario 5: Rollback and Drift Recovery",
        "description": "Recovers from context drift by rolling back non-destructively to an earlier commit.",
    },
    {
        "id": "agent_workflow",
        "title": "5-Session TaskFlow Software Development Assistant",
        "description": "End-to-end 5-session realistic AI coding assistant workflow across branches and recovery.",
    },
]


@router.get("/status")
def get_demo_status() -> dict:
    demo_db = resolve_demo_db_path()
    exists = Path(demo_db).exists()
    return {
        "demo_db_path": demo_db,
        "initialized": exists,
        "offline_capable": True,
        "scenarios": SCENARIO_CATALOG,
    }


@router.post("/run")
def post_run_demo(body: DemoRunRequest) -> dict:
    demo_db = resolve_demo_db_path()
    if body.scenario_id == "agent_workflow":
        stages = run_realistic_agent_workflow(demo_db)
        return {
            "kind": "agent_workflow",
            "demo_db_path": demo_db,
            "stages": to_jsonable(stages),
        }

    valid_ids = {s["id"] for s in SCENARIO_CATALOG if s["id"] != "agent_workflow"}
    if body.scenario_id not in valid_ids:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown demo scenario '{body.scenario_id}'.",
        )
    result = run_demo_scenario(body.scenario_id, demo_db)
    return {
        "kind": "scenario",
        "demo_db_path": demo_db,
        "result": to_jsonable(result),
    }


@router.post("/reset")
def post_reset_demo() -> dict:
    demo_db = resolve_demo_db_path()
    reset_demo_database(demo_db)
    return {
        "status": "reset",
        "demo_db_path": demo_db,
        "message": "Isolated demo database reset cleanly.",
    }
