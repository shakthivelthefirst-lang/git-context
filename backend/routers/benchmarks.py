"""Phase 4 benchmark results router."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from backend.services.benchmark_service import (
    load_benchmark_csv,
    load_benchmark_results,
)

router = APIRouter(prefix="/api/benchmarks", tags=["benchmarks"])


@router.get("")
def get_benchmarks() -> dict:
    return load_benchmark_results()


@router.get("/csv/{filename}")
def get_benchmark_csv(filename: str) -> PlainTextResponse:
    content = load_benchmark_csv(filename)
    if content is None:
        raise HTTPException(status_code=404, detail=f"Benchmark CSV '{filename}' not found.")
    return PlainTextResponse(content=content, media_type="text/csv")
