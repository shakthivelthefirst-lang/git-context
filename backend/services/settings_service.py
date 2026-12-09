"""Key-safe settings and system configuration visibility service."""

from __future__ import annotations

import os
from typing import Any

from gitcontext.config import GitContextConfig
from gitcontext.engine import GitContextEngine


def build_key_safe_settings(engine: GitContextEngine, db_path: str) -> dict[str, Any]:
    """Return non-sensitive configuration, provider availability, and product metadata."""
    cfg = engine.config
    groq_configured = bool(getattr(cfg, "groq_api_key", None) or os.getenv("GROQ_API_KEY"))
    openrouter_configured = bool(
        getattr(cfg, "openrouter_api_key", None) or os.getenv("OPENROUTER_API_KEY")
    )
    postgres_configured = bool(getattr(cfg, "postgres_dsn", None) or os.getenv("POSTGRES_DSN"))

    counter = engine.token_counter
    tokenizer_impl = type(counter).__name__
    counting_mode = getattr(counter, "counting_method", "estimated")

    return {
        "application": {
            "name": "GitContext-AI",
            "subtitle": "Version-Controlled Semantic DAG Context Engine with BranchMerge Orchestration and Explanatory Pruning",
            "version": "6.0.0",
            "ui_stack": "React + TypeScript + FastAPI",
        },
        "mode": {
            "offline_deterministic": not (groq_configured or openrouter_configured),
            "storage_backend": "sqlite",
            "sqlite_path": db_path,
        },
        "providers": {
            "active_provider": cfg.llm_provider,
            "active_model": cfg.llm_model,
            "groq_api_key_configured": groq_configured,
            "openrouter_api_key_configured": openrouter_configured,
            "postgres_dsn_configured": postgres_configured,
        },
        "tokenizer": {
            "implementation": tokenizer_impl,
            "counting_mode": counting_mode,
        },
        "security": {
            "secrets_redacted": True,
            "api_keys_exposed": False,
        },
    }
