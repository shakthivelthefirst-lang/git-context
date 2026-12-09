"""Configuration loader for GitContext-AI."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GitContextConfig:
    """Runtime configuration loaded from environment variables and optional .env file."""

    llm_provider: str = "offline"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: float = 15.0
    llm_max_retries: int = 2
    database_url: str = ""
    sqlite_path: str = "gitcontext.db"
    log_level: str = "INFO"

    @classmethod
    def from_env(cls, env_path: str | Path | None = ".env") -> "GitContextConfig":
        """Load configuration from a .env file (if present) and process environment."""
        file_values: dict[str, str] = {}
        if env_path is not None:
            path = Path(env_path)
            if path.is_file():
                for raw_line in path.read_text(encoding="utf-8").splitlines():
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, _, value = line.partition("=")
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if key:
                        file_values[key] = value

        def get(name: str, default: str = "") -> str:
            return os.environ.get(name, file_values.get(name, default)).strip()

        provider = get("LLM_PROVIDER", "offline").lower() or "offline"
        api_key = get("LLM_API_KEY", "")
        if not api_key and provider == "groq":
            api_key = get("GROQ_API_KEY", "")

        try:
            timeout = float(get("LLM_TIMEOUT_SECONDS", "15.0") or "15.0")
        except ValueError:
            timeout = 15.0
        try:
            retries = int(get("LLM_MAX_RETRIES", "2") or "2")
        except ValueError:
            retries = 2

        return cls(
            llm_provider=provider,
            llm_api_key=api_key,
            llm_model=get("LLM_MODEL", ""),
            llm_base_url=get("LLM_BASE_URL", ""),
            llm_timeout_seconds=max(0.5, timeout),
            llm_max_retries=max(0, retries),
            database_url=get("DATABASE_URL", ""),
            sqlite_path=get("SQLITE_PATH", "gitcontext.db") or "gitcontext.db",
            log_level=get("LOG_LEVEL", "INFO").upper() or "INFO",
        )


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure and return the package logger."""
    logger = logging.getLogger("gitcontext")
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(numeric_level)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger
