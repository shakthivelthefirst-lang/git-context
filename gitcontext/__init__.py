"""GitContext-AI Phase 1: Architecture & Core Memory Engine."""

from gitcontext.config import GitContextConfig
from gitcontext.engine import GitContextEngine, IngestionResult
from gitcontext.models import (
    ActiveContextPointer,
    ActiveContextWindow,
    AnchorConflict,
    AnchorIntegrityReport,
    ArbiterAction,
    ArbiterDecision,
    Branch,
    CompressedRepresentation,
    ContextCommit,
    ContextDiff,
    ContextNode,
    MemoryClass,
    MergeConflict,
    MergeResult,
    ProviderUsageSummary,
    StreamRecord,
    TokenMetrics,
)
from gitcontext.vcs import DAGValidationError, VersionControlEngine

__all__ = [
    "ActiveContextPointer",
    "ActiveContextWindow",
    "AnchorConflict",
    "AnchorIntegrityReport",
    "ArbiterAction",
    "ArbiterDecision",
    "Branch",
    "CompressedRepresentation",
    "ContextCommit",
    "ContextDiff",
    "ContextNode",
    "DAGValidationError",
    "GitContextConfig",
    "GitContextEngine",
    "IngestionResult",
    "MemoryClass",
    "MergeConflict",
    "MergeResult",
    "ProviderUsageSummary",
    "StreamRecord",
    "TokenMetrics",
    "VersionControlEngine",
]
