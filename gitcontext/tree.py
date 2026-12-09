"""Hierarchical Context Tree Generator with SHA-256 DAG readiness for Phase 2."""

from __future__ import annotations

import json

from gitcontext.models import ContextNode, StreamRecord, compute_sha256


class HierarchicalContextTreeGenerator:
    """
    Organizes incoming StreamRecords into a topic-grouped hierarchical tree.
    Each node receives a content-addressed SHA-256 node_id and tracks
    commit_parent_hashes so Phase 2's Git-style Commit & Branch Engine can
    build directly on these DAG links.
    """

    def __init__(self) -> None:
        self._topic_heads: dict[str, str] = {}

    def seed_topic_head(self, topic: str, node_id: str) -> None:
        """Restore the latest head node_id for a topic after restart."""
        self._topic_heads[topic] = node_id

    def add_record(
        self,
        record: StreamRecord,
        parent_id: str | None = None,
    ) -> ContextNode:
        """Create a content-addressed ContextNode linked to its topic parent."""
        effective_parent = parent_id if parent_id is not None else self._topic_heads.get(record.topic)
        parent_hashes = [effective_parent] if effective_parent else []

        payload = json.dumps(
            {
                "record_id": record.record_id,
                "content_hash": record.content_hash,
                "topic": record.topic,
                "parent_hashes": parent_hashes,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        node_id = compute_sha256(payload)
        node = ContextNode(
            node_id=node_id,
            topic=record.topic,
            record_id=record.record_id,
            parent_id=effective_parent,
            commit_parent_hashes=parent_hashes,
        )
        self._topic_heads[record.topic] = node_id
        return node
