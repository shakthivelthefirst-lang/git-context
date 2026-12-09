"""PostgreSQL implementation of StorageBackend using psycopg (v3)."""

from __future__ import annotations

import json

from gitcontext.models import (
    ActiveContextPointer,
    ArbiterAction,
    ArbiterDecision,
    Branch,
    CompressedRepresentation,
    ContextCommit,
    ContextNode,
    MemoryClass,
    StreamRecord,
)
from gitcontext.storage.base import StorageBackend


class PostgresStorageBackend(StorageBackend):
    """
    PostgreSQL storage backend powered by psycopg (v3).
    Requires `psycopg` (`pip install psycopg[binary]`) and a running PostgreSQL
    instance specified via `DATABASE_URL`.
    """

    def __init__(self, database_url: str) -> None:
        if not database_url:
            raise ValueError("database_url must be provided for PostgresStorageBackend")
        try:
            import psycopg  # type: ignore[import-not-found]
            from psycopg.rows import dict_row  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ImportError(
                "psycopg is required for PostgresStorageBackend. "
                "Install it with: pip install psycopg[binary]"
            ) from exc

        self._conn = psycopg.connect(database_url, row_factory=dict_row)

    def initialize(self) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS original_records (
                    seq_id BIGSERIAL PRIMARY KEY,
                    record_id TEXT UNIQUE NOT NULL,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    original_content TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    metadata_json JSONB NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pg_orig_session_topic
                    ON original_records(session_id, topic, seq_id);

                CREATE TABLE IF NOT EXISTS compressed_representations (
                    seq_id BIGSERIAL PRIMARY KEY,
                    rep_id TEXT UNIQUE NOT NULL,
                    record_id TEXT NOT NULL REFERENCES original_records(record_id),
                    session_id TEXT NOT NULL,
                    memory_class TEXT NOT NULL,
                    compressed_content TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    token_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    source_content_hash TEXT NOT NULL DEFAULT '',
                    is_milestone_extraction BOOLEAN NOT NULL DEFAULT FALSE
                );
                CREATE INDEX IF NOT EXISTS idx_pg_rep_session_topic
                    ON compressed_representations(session_id, topic, memory_class, seq_id);

                CREATE TABLE IF NOT EXISTS arbiter_decisions (
                    seq_id BIGSERIAL PRIMARY KEY,
                    decision_id TEXT UNIQUE NOT NULL,
                    record_id TEXT NOT NULL REFERENCES original_records(record_id),
                    session_id TEXT NOT NULL,
                    original_content TEXT NOT NULL,
                    assigned_class TEXT NOT NULL,
                    action TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    original_tokens INTEGER NOT NULL,
                    resulting_tokens INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    topic TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pg_arbiter_session_topic
                    ON arbiter_decisions(session_id, topic, seq_id);

                CREATE TABLE IF NOT EXISTS context_nodes (
                    seq_id BIGSERIAL PRIMARY KEY,
                    node_id TEXT UNIQUE NOT NULL,
                    session_id TEXT NOT NULL,
                    parent_id TEXT,
                    commit_parent_hashes_json JSONB NOT NULL,
                    topic TEXT NOT NULL,
                    record_id TEXT NOT NULL REFERENCES original_records(record_id),
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pg_nodes_session_topic
                    ON context_nodes(session_id, topic, seq_id);

                CREATE TABLE IF NOT EXISTS commits (
                    seq_id BIGSERIAL PRIMARY KEY,
                    commit_id TEXT UNIQUE NOT NULL,
                    session_id TEXT NOT NULL,
                    parent_commit_ids_json JSONB NOT NULL,
                    timestamp TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    record_ids_json JSONB NOT NULL,
                    verbatim_anchor_ids_json JSONB NOT NULL,
                    distilled_summary_ids_json JSONB NOT NULL,
                    pruned_ephemera_ids_json JSONB NOT NULL,
                    arbiter_decision_ids_json JSONB NOT NULL,
                    token_stats_json JSONB NOT NULL,
                    message TEXT NOT NULL DEFAULT '',
                    is_merge BOOLEAN NOT NULL DEFAULT FALSE,
                    merge_metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb
                );
                CREATE INDEX IF NOT EXISTS idx_pg_commits_session
                    ON commits(session_id, seq_id);

                CREATE TABLE IF NOT EXISTS branches (
                    session_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    head_commit_id TEXT,
                    created_at TEXT NOT NULL,
                    created_from_commit_id TEXT,
                    PRIMARY KEY (session_id, name)
                );

                CREATE TABLE IF NOT EXISTS active_pointers (
                    session_id TEXT PRIMARY KEY,
                    active_branch TEXT NOT NULL,
                    active_commit_id TEXT,
                    updated_at TEXT NOT NULL
                );
                """
            )
        self._conn.commit()

    def save_ingestion(
        self,
        record: StreamRecord,
        node: ContextNode,
        decision: ArbiterDecision,
        representation: CompressedRepresentation,
        preserved_milestone: CompressedRepresentation | None = None,
    ) -> None:
        try:
            with self._conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO original_records (
                        record_id, session_id, role, original_content,
                        topic, content_hash, timestamp, metadata_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    """,
                    (
                        record.record_id,
                        record.session_id,
                        record.role,
                        record.content,
                        record.topic,
                        record.content_hash,
                        record.timestamp,
                        json.dumps(record.metadata, ensure_ascii=False),
                    ),
                )
                cur.execute(
                    """
                    INSERT INTO context_nodes (
                        node_id, session_id, parent_id, commit_parent_hashes_json,
                        topic, record_id, created_at
                    ) VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s)
                    """,
                    (
                        node.node_id,
                        record.session_id,
                        node.parent_id,
                        json.dumps(node.commit_parent_hashes),
                        node.topic,
                        node.record_id,
                        node.created_at,
                    ),
                )
                cur.execute(
                    """
                    INSERT INTO arbiter_decisions (
                        decision_id, record_id, session_id, original_content,
                        assigned_class, action, reason, original_tokens,
                        resulting_tokens, timestamp, topic
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        decision.decision_id,
                        decision.record_id,
                        record.session_id,
                        decision.original_content,
                        decision.assigned_class.value,
                        decision.action.value,
                        decision.reason,
                        decision.original_tokens,
                        decision.resulting_tokens,
                        decision.timestamp,
                        decision.topic,
                    ),
                )
                self._insert_representation(cur, record.session_id, representation)
                if preserved_milestone is not None:
                    self._insert_representation(cur, record.session_id, preserved_milestone)
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise

    @staticmethod
    def _insert_representation(
        cur, session_id: str, rep: CompressedRepresentation
    ) -> None:
        cur.execute(
            """
            INSERT INTO compressed_representations (
                rep_id, record_id, session_id, memory_class,
                compressed_content, topic, token_count, created_at,
                source_content_hash, is_milestone_extraction
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                rep.rep_id,
                rep.record_id,
                session_id,
                rep.memory_class.value,
                rep.compressed_content,
                rep.topic,
                rep.token_count,
                rep.created_at,
                rep.source_content_hash,
                rep.is_milestone_extraction,
            ),
        )

    def get_record_by_id(self, record_id: str) -> StreamRecord | None:
        with self._conn.cursor() as cur:
            cur.execute("SELECT * FROM original_records WHERE record_id = %s", (record_id,))
            row = cur.fetchone()
        if row is None:
            return None
        return StreamRecord(
            record_id=row["record_id"],
            session_id=row["session_id"],
            role=row["role"],
            content=row["original_content"],
            topic=row["topic"],
            timestamp=row["timestamp"],
            metadata=row["metadata_json"]
            if isinstance(row["metadata_json"], dict)
            else json.loads(row["metadata_json"]),
            content_hash=row["content_hash"],
        )

    def get_original_records(
        self, session_id: str, topic: str | None = None
    ) -> list[StreamRecord]:
        query = "SELECT * FROM original_records WHERE session_id = %s"
        params: list[str] = [session_id]
        if topic is not None:
            query += " AND topic = %s"
            params.append(topic)
        query += " ORDER BY seq_id ASC"
        with self._conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
        return [
            StreamRecord(
                record_id=row["record_id"],
                session_id=row["session_id"],
                role=row["role"],
                content=row["original_content"],
                topic=row["topic"],
                timestamp=row["timestamp"],
                metadata=row["metadata_json"]
                if isinstance(row["metadata_json"], dict)
                else json.loads(row["metadata_json"]),
                content_hash=row["content_hash"],
            )
            for row in rows
        ]

    def get_representations(
        self,
        session_id: str,
        topic: str | None = None,
        memory_class: MemoryClass | None = None,
    ) -> list[CompressedRepresentation]:
        query = "SELECT * FROM compressed_representations WHERE session_id = %s"
        params: list[str] = [session_id]
        if topic is not None:
            query += " AND topic = %s"
            params.append(topic)
        if memory_class is not None:
            query += " AND memory_class = %s"
            params.append(memory_class.value)
        query += " ORDER BY seq_id ASC"
        with self._conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
        return [
            CompressedRepresentation(
                rep_id=row["rep_id"],
                record_id=row["record_id"],
                memory_class=MemoryClass(row["memory_class"]),
                compressed_content=row["compressed_content"],
                topic=row["topic"],
                token_count=int(row["token_count"]),
                created_at=row["created_at"],
                source_content_hash=row.get("source_content_hash", ""),
                is_milestone_extraction=bool(row.get("is_milestone_extraction", False)),
            )
            for row in rows
        ]

    def get_arbiter_decisions(
        self, session_id: str, topic: str | None = None
    ) -> list[ArbiterDecision]:
        query = "SELECT * FROM arbiter_decisions WHERE session_id = %s"
        params: list[str] = [session_id]
        if topic is not None:
            query += " AND topic = %s"
            params.append(topic)
        query += " ORDER BY seq_id ASC"
        with self._conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
        return [
            ArbiterDecision(
                decision_id=row["decision_id"],
                record_id=row["record_id"],
                original_content=row["original_content"],
                assigned_class=MemoryClass(row["assigned_class"]),
                action=ArbiterAction(row["action"]),
                reason=row["reason"],
                original_tokens=int(row["original_tokens"]),
                resulting_tokens=int(row["resulting_tokens"]),
                timestamp=row["timestamp"],
                topic=row["topic"],
            )
            for row in rows
        ]

    def get_context_nodes(
        self, session_id: str, topic: str | None = None
    ) -> list[ContextNode]:
        query = "SELECT * FROM context_nodes WHERE session_id = %s"
        params: list[str] = [session_id]
        if topic is not None:
            query += " AND topic = %s"
            params.append(topic)
        query += " ORDER BY seq_id ASC"
        with self._conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
        return [
            ContextNode(
                node_id=row["node_id"],
                parent_id=row["parent_id"],
                commit_parent_hashes=row["commit_parent_hashes_json"]
                if isinstance(row["commit_parent_hashes_json"], list)
                else json.loads(row["commit_parent_hashes_json"]),
                topic=row["topic"],
                record_id=row["record_id"],
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def get_topic_heads(self, session_id: str) -> dict[str, str]:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT topic, node_id FROM context_nodes WHERE session_id = %s ORDER BY seq_id ASC",
                (session_id,),
            )
            rows = cur.fetchall()
        return {row["topic"]: row["node_id"] for row in rows}

    def purge_ephemera(self, session_id: str) -> int:
        with self._conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM compressed_representations
                WHERE session_id = %s AND memory_class = %s
                """,
                (session_id, MemoryClass.PRUNED_EPHEMERA.value),
            )
            deleted = cur.rowcount
        self._conn.commit()
        return deleted

    def close(self) -> None:
        self._conn.close()

    # --- Phase 2: Version Control Storage Methods ---

    def save_commit(self, commit: ContextCommit) -> None:
        try:
            with self._conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO commits (
                        commit_id, session_id, parent_commit_ids_json, timestamp, topic,
                        record_ids_json, verbatim_anchor_ids_json, distilled_summary_ids_json,
                        pruned_ephemera_ids_json, arbiter_decision_ids_json, token_stats_json,
                        message, is_merge, merge_metadata_json
                    ) VALUES (%s, %s, %s::jsonb, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s, %s::jsonb)
                    """,
                    (
                        commit.commit_id,
                        commit.session_id,
                        json.dumps(commit.parent_commit_ids),
                        commit.timestamp,
                        commit.topic,
                        json.dumps(commit.record_ids),
                        json.dumps(commit.verbatim_anchor_ids),
                        json.dumps(commit.distilled_summary_ids),
                        json.dumps(commit.pruned_ephemera_ids),
                        json.dumps(commit.arbiter_decision_ids),
                        json.dumps(commit.token_stats),
                        commit.message,
                        commit.is_merge,
                        json.dumps(commit.merge_metadata, ensure_ascii=False),
                    ),
                )
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise

    @staticmethod
    def _decode_json(val):
        return json.loads(val) if isinstance(val, str) else val

    def _row_to_commit(self, row: dict) -> ContextCommit:
        return ContextCommit(
            commit_id=row["commit_id"],
            parent_commit_ids=self._decode_json(row["parent_commit_ids_json"]),
            timestamp=row["timestamp"],
            topic=row["topic"],
            session_id=row["session_id"],
            record_ids=self._decode_json(row["record_ids_json"]),
            verbatim_anchor_ids=self._decode_json(row["verbatim_anchor_ids_json"]),
            distilled_summary_ids=self._decode_json(row["distilled_summary_ids_json"]),
            pruned_ephemera_ids=self._decode_json(row["pruned_ephemera_ids_json"]),
            arbiter_decision_ids=self._decode_json(row["arbiter_decision_ids_json"]),
            token_stats=self._decode_json(row["token_stats_json"]),
            message=row["message"],
            is_merge=bool(row["is_merge"]),
            merge_metadata=self._decode_json(row["merge_metadata_json"]),
        )

    def get_commit(self, commit_id: str) -> ContextCommit | None:
        with self._conn.cursor() as cur:
            cur.execute("SELECT * FROM commits WHERE commit_id = %s", (commit_id,))
            row = cur.fetchone()
        return self._row_to_commit(row) if row is not None else None

    def list_commits(self, session_id: str) -> list[ContextCommit]:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM commits WHERE session_id = %s ORDER BY seq_id ASC",
                (session_id,),
            )
            rows = cur.fetchall()
        return [self._row_to_commit(r) for r in rows]

    def save_branch(self, branch: Branch) -> None:
        try:
            with self._conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO branches (
                        session_id, name, head_commit_id, created_at, created_from_commit_id
                    ) VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT(session_id, name) DO UPDATE SET
                        head_commit_id = EXCLUDED.head_commit_id
                    """,
                    (
                        branch.session_id,
                        branch.name,
                        branch.head_commit_id,
                        branch.created_at,
                        branch.created_from_commit_id,
                    ),
                )
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise

    def get_branch(self, session_id: str, branch_name: str) -> Branch | None:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM branches WHERE session_id = %s AND name = %s",
                (session_id, branch_name),
            )
            row = cur.fetchone()
        if row is None:
            return None
        return Branch(
            session_id=row["session_id"],
            name=row["name"],
            head_commit_id=row["head_commit_id"],
            created_at=row["created_at"],
            created_from_commit_id=row["created_from_commit_id"],
        )

    def list_branches(self, session_id: str) -> list[Branch]:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM branches WHERE session_id = %s ORDER BY created_at ASC",
                (session_id,),
            )
            rows = cur.fetchall()
        return [
            Branch(
                session_id=r["session_id"],
                name=r["name"],
                head_commit_id=r["head_commit_id"],
                created_at=r["created_at"],
                created_from_commit_id=r["created_from_commit_id"],
            )
            for r in rows
        ]

    def set_active_pointer(self, pointer: ActiveContextPointer) -> None:
        try:
            with self._conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO active_pointers (
                        session_id, active_branch, active_commit_id, updated_at
                    ) VALUES (%s, %s, %s, %s)
                    ON CONFLICT(session_id) DO UPDATE SET
                        active_branch = EXCLUDED.active_branch,
                        active_commit_id = EXCLUDED.active_commit_id,
                        updated_at = EXCLUDED.updated_at
                    """,
                    (
                        pointer.session_id,
                        pointer.active_branch,
                        pointer.active_commit_id,
                        pointer.updated_at,
                    ),
                )
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise

    def get_active_pointer(self, session_id: str) -> ActiveContextPointer | None:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM active_pointers WHERE session_id = %s", (session_id,)
            )
            row = cur.fetchone()
        if row is None:
            return None
        return ActiveContextPointer(
            session_id=row["session_id"],
            active_branch=row["active_branch"],
            active_commit_id=row["active_commit_id"],
            updated_at=row["updated_at"],
        )

    def get_representations_by_ids(
        self, rep_ids: list[str]
    ) -> list[CompressedRepresentation]:
        if not rep_ids:
            return []
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM compressed_representations WHERE rep_id = ANY(%s) ORDER BY seq_id ASC",
                (rep_ids,),
            )
            rows = cur.fetchall()
        return [
            CompressedRepresentation(
                rep_id=row["rep_id"],
                record_id=row["record_id"],
                memory_class=MemoryClass(row["memory_class"]),
                compressed_content=row["compressed_content"],
                topic=row["topic"],
                token_count=int(row["token_count"]),
                created_at=row["created_at"],
                source_content_hash=row.get("source_content_hash", ""),
                is_milestone_extraction=bool(row.get("is_milestone_extraction", False)),
            )
            for row in rows
        ]
