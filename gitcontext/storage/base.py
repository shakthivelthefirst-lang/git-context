"""Abstract storage backend interface for GitContext-AI."""

from __future__ import annotations

from abc import ABC, abstractmethod

from gitcontext.models import (
    ActiveContextPointer,
    ArbiterDecision,
    Branch,
    CompressedRepresentation,
    ContextCommit,
    ContextNode,
    MemoryClass,
    StreamRecord,
)


class StorageBackend(ABC):
    """Persistent storage contract separating original content from compressed memory."""

    @abstractmethod
    def initialize(self) -> None:
        """Create tables and indexes if they do not exist."""

    @abstractmethod
    def save_ingestion(
        self,
        record: StreamRecord,
        node: ContextNode,
        decision: ArbiterDecision,
        representation: CompressedRepresentation,
        preserved_milestone: CompressedRepresentation | None = None,
    ) -> None:
        """Atomically persist all artifacts of a single record ingestion."""

    @abstractmethod
    def get_original_records(
        self, session_id: str, topic: str | None = None
    ) -> list[StreamRecord]:
        """Retrieve original un-compressed records for a session (and optional topic)."""

    @abstractmethod
    def get_record_by_id(self, record_id: str) -> StreamRecord | None:
        """Retrieve a single historical original record by record_id."""

    @abstractmethod
    def get_representations(
        self,
        session_id: str,
        topic: str | None = None,
        memory_class: MemoryClass | None = None,
    ) -> list[CompressedRepresentation]:
        """Retrieve stored representations for a session."""

    @abstractmethod
    def get_arbiter_decisions(
        self, session_id: str, topic: str | None = None
    ) -> list[ArbiterDecision]:
        """Retrieve Compression Arbiter decisions for a session."""

    @abstractmethod
    def get_context_nodes(
        self, session_id: str, topic: str | None = None
    ) -> list[ContextNode]:
        """Retrieve hierarchical context tree nodes for a session."""

    @abstractmethod
    def get_topic_heads(self, session_id: str) -> dict[str, str]:
        """Return the latest node_id per topic for restoring DAG state after restart."""

    @abstractmethod
    def purge_ephemera(self, session_id: str) -> int:
        """Delete PRUNED_EPHEMERA representations marked for GC; return count deleted."""

    @abstractmethod
    def close(self) -> None:
        """Close underlying database connections."""

    # --- Phase 2: Version Control Storage Methods ---

    @abstractmethod
    def save_commit(self, commit: ContextCommit) -> None:
        """Persist an immutable commit; raise if commit_id already exists."""

    def save_commit_atomic(
        self,
        commit: ContextCommit,
        branch: Branch | None = None,
        pointer: ActiveContextPointer | None = None,
    ) -> None:
        """Atomically persist commit and optional branch/active pointer updates."""
        self.save_commit(commit)
        if branch is not None:
            self.save_branch(branch)
        if pointer is not None:
            self.set_active_pointer(pointer)

    @abstractmethod
    def get_commit(self, commit_id: str) -> ContextCommit | None:
        """Retrieve a commit by SHA-256 commit_id."""

    @abstractmethod
    def list_commits(self, session_id: str) -> list[ContextCommit]:
        """List all commits for a session in creation order."""

    @abstractmethod
    def save_branch(self, branch: Branch) -> None:
        """Create or update a branch pointer."""

    @abstractmethod
    def get_branch(self, session_id: str, branch_name: str) -> Branch | None:
        """Retrieve a branch by session and name."""

    @abstractmethod
    def list_branches(self, session_id: str) -> list[Branch]:
        """List all branches for a session."""

    @abstractmethod
    def set_active_pointer(self, pointer: ActiveContextPointer) -> None:
        """Persist the active branch/commit pointer for a session."""

    @abstractmethod
    def get_active_pointer(self, session_id: str) -> ActiveContextPointer | None:
        """Retrieve the active branch/commit pointer for a session."""

    @abstractmethod
    def get_representations_by_ids(
        self, rep_ids: list[str]
    ) -> list[CompressedRepresentation]:
        """Retrieve representations matching the given rep_ids."""
