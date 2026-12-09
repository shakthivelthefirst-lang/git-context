"""Core domain models for GitContext-AI Phase 1."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def compute_sha256(payload: str) -> str:
    """Compute a deterministic SHA-256 hex digest."""
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class MemoryClass(str, Enum):
    """The three GitContext-AI memory classes."""

    VERBATIM_ANCHOR = "VERBATIM_ANCHOR"
    DISTILLED_SUMMARY = "DISTILLED_SUMMARY"
    PRUNED_EPHEMERA = "PRUNED_EPHEMERA"


class ArbiterAction(str, Enum):
    """Actions recorded by the Compression Arbiter."""

    KEEP = "KEEP"
    SUMMARIZE = "SUMMARIZE"
    DISCARD = "DISCARD"


@dataclass(frozen=True)
class StreamRecord:
    """Raw event from the Agent Task Execution & Tool Action Stream."""

    session_id: str
    role: str
    content: str
    topic: str = "general"
    record_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    timestamp: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)
    content_hash: str = ""

    def __post_init__(self) -> None:
        if not self.session_id or not self.session_id.strip():
            raise ValueError("session_id must be non-empty")
        if not self.role or not self.role.strip():
            raise ValueError("role must be non-empty")
        if self.content is None:
            raise ValueError("content must not be None")
        if not self.topic or not self.topic.strip():
            object.__setattr__(self, "topic", "general")
        if not self.content_hash:
            canonical = json.dumps(
                {
                    "session_id": self.session_id,
                    "role": self.role,
                    "content": self.content,
                    "topic": self.topic,
                },
                sort_keys=True,
                ensure_ascii=False,
            )
            object.__setattr__(self, "content_hash", compute_sha256(canonical))


@dataclass
class ContextNode:
    """Hierarchical context tree node with SHA-256 DAG links for Phase 2 commits."""

    node_id: str
    topic: str
    record_id: str
    parent_id: str | None = None
    commit_parent_hashes: list[str] = field(default_factory=list)
    children_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now_iso)


@dataclass(frozen=True)
class CompressedRepresentation:
    """Stored compressed or retained representation, separate from original content."""

    record_id: str
    memory_class: MemoryClass
    compressed_content: str
    topic: str
    token_count: int
    rep_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    created_at: str = field(default_factory=utc_now_iso)
    source_content_hash: str = ""
    is_milestone_extraction: bool = False


@dataclass(frozen=True)
class ArbiterDecision:
    """Transparent Compression Arbiter decision log entry."""

    record_id: str
    original_content: str
    assigned_class: MemoryClass
    action: ArbiterAction
    reason: str
    original_tokens: int
    resulting_tokens: int
    topic: str
    decision_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    timestamp: str = field(default_factory=utc_now_iso)


@dataclass(frozen=True)
class ProviderUsageSummary:
    """Aggregated token usage reported directly by remote LLM providers."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    calls_with_usage: int = 0


@dataclass(frozen=True)
class TokenMetrics:
    """Measured token accounting across original, retained, distilled, and pruned memory."""

    original_tokens: int
    retained_verbatim_tokens: int
    distilled_summary_tokens: int
    pruned_tokens: int
    final_active_tokens: int
    reduction_percentage: float
    preserved_milestone_tokens: int = 0
    counting_method: str = "estimated"
    provider_usage: ProviderUsageSummary | None = None


@dataclass(frozen=True)
class AnchorConflict:
    """Detected contradiction between two Verbatim Anchors."""

    existing_record_id: str
    new_record_id: str
    topic: str
    existing_text: str
    new_text: str
    reason: str


@dataclass(frozen=True)
class AnchorIntegrityReport:
    """Verification report for Verbatim Anchor integrity."""

    total_anchors: int
    valid_anchors: int
    hash_mismatches: list[str]
    duplicate_anchors: int
    conflicts: list[AnchorConflict]


# --- Phase 2: Git-Style Version Control Models ---


@dataclass(frozen=True)
class ContextCommit:
    """Immutable, content-addressed SHA-256 commit in the semantic context DAG."""

    commit_id: str
    parent_commit_ids: list[str]
    timestamp: str
    topic: str
    session_id: str
    record_ids: list[str]
    verbatim_anchor_ids: list[str]
    distilled_summary_ids: list[str]
    pruned_ephemera_ids: list[str]
    arbiter_decision_ids: list[str]
    token_stats: dict[str, int | float]
    message: str = ""
    is_merge: bool = False
    merge_metadata: dict[str, Any] = field(default_factory=dict)

    @staticmethod
    def compute_commit_id(
        parent_commit_ids: list[str],
        timestamp: str,
        topic: str,
        session_id: str,
        record_ids: list[str],
        verbatim_anchor_ids: list[str],
        distilled_summary_ids: list[str],
        pruned_ephemera_ids: list[str],
        arbiter_decision_ids: list[str],
        token_stats: dict[str, int | float],
        message: str = "",
        is_merge: bool = False,
        merge_metadata: dict[str, Any] | None = None,
    ) -> str:
        payload = json.dumps(
            {
                "parent_commit_ids": parent_commit_ids,
                "timestamp": timestamp,
                "topic": topic,
                "session_id": session_id,
                "record_ids": record_ids,
                "verbatim_anchor_ids": verbatim_anchor_ids,
                "distilled_summary_ids": distilled_summary_ids,
                "pruned_ephemera_ids": pruned_ephemera_ids,
                "arbiter_decision_ids": arbiter_decision_ids,
                "token_stats": token_stats,
                "message": message,
                "is_merge": is_merge,
                "merge_metadata": merge_metadata or {},
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        return compute_sha256(payload)

    def verify_hash(self) -> bool:
        """Verify that commit_id matches the SHA-256 hash of its immutable contents."""
        expected = self.compute_commit_id(
            parent_commit_ids=self.parent_commit_ids,
            timestamp=self.timestamp,
            topic=self.topic,
            session_id=self.session_id,
            record_ids=self.record_ids,
            verbatim_anchor_ids=self.verbatim_anchor_ids,
            distilled_summary_ids=self.distilled_summary_ids,
            pruned_ephemera_ids=self.pruned_ephemera_ids,
            arbiter_decision_ids=self.arbiter_decision_ids,
            token_stats=self.token_stats,
            message=self.message,
            is_merge=self.is_merge,
            merge_metadata=self.merge_metadata,
        )
        return self.commit_id == expected


@dataclass(frozen=True)
class Branch:
    """Named branch pointer in a session's context DAG."""

    session_id: str
    name: str
    head_commit_id: str | None
    created_at: str = field(default_factory=utc_now_iso)
    created_from_commit_id: str | None = None


@dataclass(frozen=True)
class ActiveContextPointer:
    """Tracks the active branch and commit pointer for a session (supports rollback)."""

    session_id: str
    active_branch: str
    active_commit_id: str | None
    updated_at: str = field(default_factory=utc_now_iso)


@dataclass(frozen=True)
class ContextDiff:
    """Structured diff comparing two commits or branches."""

    base_ref: str
    target_ref: str
    added_record_ids: list[str]
    removed_record_ids: list[str]
    modified_summaries: list[dict[str, str]]
    anchor_changes: dict[str, list[str]]
    classification_changes: list[dict[str, str]]
    decision_changes: list[dict[str, str]]
    token_delta: dict[str, int | float]


@dataclass(frozen=True)
class MergeConflict:
    """Unresolved conflict detected during a non-destructive branch merge."""

    conflict_id: str
    conflict_type: str  # "anchor_conflict" | "summary_conflict"
    topic: str
    source_value: str
    target_value: str
    reason: str


@dataclass(frozen=True)
class MergeResult:
    """Result of a non-destructive merge operation."""

    merged: bool
    source_branch: str
    target_branch: str
    common_ancestor_id: str | None
    merge_commit: ContextCommit | None
    conflicts: list[MergeConflict]
    preserved_anchor_ids: list[str]


@dataclass(frozen=True)
class ActiveContextWindow:
    """Minimal active context window assembled from stored memory."""

    session_id: str
    topic_filter: str | None
    verbatim_anchors: list[CompressedRepresentation]
    distilled_summaries: list[CompressedRepresentation]
    total_tokens: int
    assembled_at: str = field(default_factory=utc_now_iso)

    def render(self) -> str:
        """Render the assembled active context into a model-independent text prompt."""
        sections: list[str] = []
        if self.verbatim_anchors:
            anchor_lines = [
                f"- [{rep.topic}] {rep.compressed_content}"
                for rep in self.verbatim_anchors
            ]
            sections.append("## Verbatim Anchors (Exact)\n" + "\n".join(anchor_lines))
        if self.distilled_summaries:
            summary_lines = [
                f"- [{rep.topic}] {rep.compressed_content}"
                for rep in self.distilled_summaries
            ]
            sections.append("## Distilled State Summaries\n" + "\n".join(summary_lines))
        return "\n\n".join(sections)
