"""SQLite implementation of StorageBackend for offline/local persistence."""

from __future__ import annotations

import json
import sqlite3
import threading
from collections import OrderedDict
from pathlib import Path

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


class SQLiteStorageBackend(StorageBackend):
    """Zero-dependency SQLite storage backend with checkpoint+delta commit storage."""

    _CHECKPOINT_INTERVAL = 100
    _CACHE_MAXSIZE = 2048

    def __init__(self, db_path: str | Path = "gitcontext.db") -> None:
        self._db_path = str(db_path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            self._db_path, timeout=15.0, check_same_thread=False
        )
        try:
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON;")
            self._conn.execute("PRAGMA busy_timeout = 10000;")
            if self._db_path != ":memory:":
                self._conn.execute("PRAGMA journal_mode = WAL;")
                self._conn.execute("PRAGMA synchronous = NORMAL;")
        except Exception:
            self._conn.close()
            raise
        self._commit_cache: OrderedDict[str, ContextCommit] = OrderedDict()
        self._rep_cache: OrderedDict[str, CompressedRepresentation] = OrderedDict()

    def initialize(self) -> None:
        with self._lock, self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS original_records (
                    record_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    original_content TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_orig_session_topic
                    ON original_records(session_id, topic, timestamp);

                CREATE TABLE IF NOT EXISTS compressed_representations (
                    rep_id TEXT PRIMARY KEY,
                    record_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    memory_class TEXT NOT NULL,
                    compressed_content TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    token_count INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    source_content_hash TEXT NOT NULL DEFAULT '',
                    is_milestone_extraction INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (record_id) REFERENCES original_records(record_id)
                );
                CREATE INDEX IF NOT EXISTS idx_rep_session_topic
                    ON compressed_representations(session_id, topic, memory_class);

                CREATE TABLE IF NOT EXISTS arbiter_decisions (
                    decision_id TEXT PRIMARY KEY,
                    record_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    original_content TEXT NOT NULL,
                    assigned_class TEXT NOT NULL,
                    action TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    original_tokens INTEGER NOT NULL,
                    resulting_tokens INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    FOREIGN KEY (record_id) REFERENCES original_records(record_id)
                );
                CREATE INDEX IF NOT EXISTS idx_arbiter_session_topic
                    ON arbiter_decisions(session_id, topic, timestamp);

                CREATE TABLE IF NOT EXISTS context_nodes (
                    node_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    parent_id TEXT,
                    commit_parent_hashes_json TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    record_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (record_id) REFERENCES original_records(record_id)
                );
                CREATE INDEX IF NOT EXISTS idx_nodes_session_topic
                    ON context_nodes(session_id, topic, created_at);

                CREATE TABLE IF NOT EXISTS commits (
                    commit_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    parent_commit_ids_json TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    record_ids_json TEXT NOT NULL,
                    verbatim_anchor_ids_json TEXT NOT NULL,
                    distilled_summary_ids_json TEXT NOT NULL,
                    pruned_ephemera_ids_json TEXT NOT NULL,
                    arbiter_decision_ids_json TEXT NOT NULL,
                    token_stats_json TEXT NOT NULL,
                    message TEXT NOT NULL DEFAULT '',
                    is_merge INTEGER NOT NULL DEFAULT 0,
                    merge_metadata_json TEXT NOT NULL DEFAULT '{}',
                    storage_mode TEXT NOT NULL DEFAULT 'full',
                    delta_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_commits_session
                    ON commits(session_id, timestamp);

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
            self._ensure_column(
                "compressed_representations",
                "source_content_hash",
                "TEXT NOT NULL DEFAULT ''",
            )
            self._ensure_column(
                "compressed_representations",
                "is_milestone_extraction",
                "INTEGER NOT NULL DEFAULT 0",
            )
            self._ensure_column(
                "commits",
                "storage_mode",
                "TEXT NOT NULL DEFAULT 'full'",
            )
            self._ensure_column(
                "commits",
                "delta_json",
                "TEXT NOT NULL DEFAULT '{}'",
            )

    def _ensure_column(self, table: str, column: str, definition: str) -> None:
        cols = {
            row["name"]
            for row in self._conn.execute(f"PRAGMA table_info({table})").fetchall()
        }
        if column not in cols:
            self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    def save_ingestion(
        self,
        record: StreamRecord,
        node: ContextNode,
        decision: ArbiterDecision,
        representation: CompressedRepresentation,
        preserved_milestone: CompressedRepresentation | None = None,
    ) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO original_records (
                    record_id, session_id, role, original_content,
                    topic, content_hash, timestamp, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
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
            self._conn.execute(
                """
                INSERT INTO context_nodes (
                    node_id, session_id, parent_id, commit_parent_hashes_json,
                    topic, record_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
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
            self._conn.execute(
                """
                INSERT INTO arbiter_decisions (
                    decision_id, record_id, session_id, original_content,
                    assigned_class, action, reason, original_tokens,
                    resulting_tokens, timestamp, topic
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            self._insert_representation(record.session_id, representation)
            if preserved_milestone is not None:
                self._insert_representation(record.session_id, preserved_milestone)

    def _insert_representation(
        self, session_id: str, rep: CompressedRepresentation
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO compressed_representations (
                rep_id, record_id, session_id, memory_class,
                compressed_content, topic, token_count, created_at,
                source_content_hash, is_milestone_extraction
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                1 if rep.is_milestone_extraction else 0,
            ),
        )

    def get_record_by_id(self, record_id: str) -> StreamRecord | None:
        row = self._conn.execute(
            "SELECT * FROM original_records WHERE record_id = ?", (record_id,)
        ).fetchone()
        if row is None:
            return None
        return StreamRecord(
            record_id=row["record_id"],
            session_id=row["session_id"],
            role=row["role"],
            content=row["original_content"],
            topic=row["topic"],
            timestamp=row["timestamp"],
            metadata=json.loads(row["metadata_json"]),
            content_hash=row["content_hash"],
        )

    def get_original_records(
        self, session_id: str, topic: str | None = None
    ) -> list[StreamRecord]:
        query = "SELECT * FROM original_records WHERE session_id = ?"
        params: list[str] = [session_id]
        if topic is not None:
            query += " AND topic = ?"
            params.append(topic)
        query += " ORDER BY rowid ASC"
        rows = self._conn.execute(query, params).fetchall()
        return [
            StreamRecord(
                record_id=row["record_id"],
                session_id=row["session_id"],
                role=row["role"],
                content=row["original_content"],
                topic=row["topic"],
                timestamp=row["timestamp"],
                metadata=json.loads(row["metadata_json"]),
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
        query = "SELECT * FROM compressed_representations WHERE session_id = ?"
        params: list[str] = [session_id]
        if topic is not None:
            query += " AND topic = ?"
            params.append(topic)
        if memory_class is not None:
            query += " AND memory_class = ?"
            params.append(memory_class.value)
        query += " ORDER BY rowid ASC"
        rows = self._conn.execute(query, params).fetchall()
        return [
            CompressedRepresentation(
                rep_id=row["rep_id"],
                record_id=row["record_id"],
                memory_class=MemoryClass(row["memory_class"]),
                compressed_content=row["compressed_content"],
                topic=row["topic"],
                token_count=int(row["token_count"]),
                created_at=row["created_at"],
                source_content_hash=row["source_content_hash"],
                is_milestone_extraction=bool(row["is_milestone_extraction"]),
            )
            for row in rows
        ]

    def get_arbiter_decisions(
        self, session_id: str, topic: str | None = None
    ) -> list[ArbiterDecision]:
        query = "SELECT * FROM arbiter_decisions WHERE session_id = ?"
        params: list[str] = [session_id]
        if topic is not None:
            query += " AND topic = ?"
            params.append(topic)
        query += " ORDER BY rowid ASC"
        rows = self._conn.execute(query, params).fetchall()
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
        query = "SELECT * FROM context_nodes WHERE session_id = ?"
        params: list[str] = [session_id]
        if topic is not None:
            query += " AND topic = ?"
            params.append(topic)
        query += " ORDER BY rowid ASC"
        rows = self._conn.execute(query, params).fetchall()
        return [
            ContextNode(
                node_id=row["node_id"],
                parent_id=row["parent_id"],
                commit_parent_hashes=json.loads(row["commit_parent_hashes_json"]),
                topic=row["topic"],
                record_id=row["record_id"],
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def get_topic_heads(self, session_id: str) -> dict[str, str]:
        rows = self._conn.execute(
            "SELECT topic, node_id FROM context_nodes WHERE session_id = ? ORDER BY rowid ASC",
            (session_id,),
        ).fetchall()
        return {row["topic"]: row["node_id"] for row in rows}

    def purge_ephemera(self, session_id: str) -> int:
        with self._conn:
            cursor = self._conn.execute(
                """
                DELETE FROM compressed_representations
                WHERE session_id = ? AND memory_class = ?
                """,
                (session_id, MemoryClass.PRUNED_EPHEMERA.value),
            )
            self._rep_cache.clear()
            return cursor.rowcount

    def close(self) -> None:
        self._conn.close()

    # --- Phase 2: Version Control Storage Methods ---

    def _cache_commit(self, commit: ContextCommit) -> None:
        self._commit_cache[commit.commit_id] = commit
        self._commit_cache.move_to_end(commit.commit_id)
        if len(self._commit_cache) > self._CACHE_MAXSIZE:
            self._commit_cache.popitem(last=False)

    def _can_store_as_delta(
        self, commit: ContextCommit, parent: ContextCommit | None, seq_num: int
    ) -> dict[str, list[str]] | None:
        if (
            commit.is_merge
            or len(commit.parent_commit_ids) != 1
            or parent is None
            or seq_num % self._CHECKPOINT_INTERVAL == 0
        ):
            return None
        checks = (
            ("r", parent.record_ids, commit.record_ids),
            ("a", parent.verbatim_anchor_ids, commit.verbatim_anchor_ids),
            ("s", parent.distilled_summary_ids, commit.distilled_summary_ids),
            ("e", parent.pruned_ephemera_ids, commit.pruned_ephemera_ids),
            ("d", parent.arbiter_decision_ids, commit.arbiter_decision_ids),
        )
        delta: dict[str, list[str]] = {}
        for key, p_list, c_list in checks:
            if len(c_list) < len(p_list) or c_list[: len(p_list)] != p_list:
                return None
            added = c_list[len(p_list) :]
            if added:
                delta[key] = added
        return delta

    def save_commit(self, commit: ContextCommit) -> None:
        self.save_commit_atomic(commit)

    def save_commit_atomic(
        self,
        commit: ContextCommit,
        branch: Branch | None = None,
        pointer: ActiveContextPointer | None = None,
    ) -> None:
        with self._lock:
            seq = self._conn.execute(
                "SELECT COUNT(*) FROM commits WHERE session_id = ?",
                (commit.session_id,),
            ).fetchone()[0]

            parent = (
                self.get_commit(commit.parent_commit_ids[0])
                if len(commit.parent_commit_ids) == 1
                else None
            )
            delta = self._can_store_as_delta(commit, parent, seq)

            if delta is not None:
                storage_mode = "delta"
                delta_str = json.dumps(delta)
                rec_json = anc_json = sum_json = eph_json = dec_json = "[]"
            else:
                storage_mode = "full"
                delta_str = "{}"
                rec_json = json.dumps(commit.record_ids)
                anc_json = json.dumps(commit.verbatim_anchor_ids)
                sum_json = json.dumps(commit.distilled_summary_ids)
                eph_json = json.dumps(commit.pruned_ephemera_ids)
                dec_json = json.dumps(commit.arbiter_decision_ids)

            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO commits (
                        commit_id, session_id, parent_commit_ids_json, timestamp, topic,
                        record_ids_json, verbatim_anchor_ids_json, distilled_summary_ids_json,
                        pruned_ephemera_ids_json, arbiter_decision_ids_json, token_stats_json,
                        message, is_merge, merge_metadata_json, storage_mode, delta_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        commit.commit_id,
                        commit.session_id,
                        json.dumps(commit.parent_commit_ids),
                        commit.timestamp,
                        commit.topic,
                        rec_json,
                        anc_json,
                        sum_json,
                        eph_json,
                        dec_json,
                        json.dumps(commit.token_stats),
                        commit.message,
                        1 if commit.is_merge else 0,
                        json.dumps(commit.merge_metadata, ensure_ascii=False),
                        storage_mode,
                        delta_str,
                    ),
                )
                if branch is not None:
                    self._conn.execute(
                        """
                        INSERT INTO branches (
                            session_id, name, head_commit_id, created_at, created_from_commit_id
                        ) VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(session_id, name) DO UPDATE SET
                            head_commit_id = excluded.head_commit_id
                        """,
                        (
                            branch.session_id,
                            branch.name,
                            branch.head_commit_id,
                            branch.created_at,
                            branch.created_from_commit_id,
                        ),
                    )
                if pointer is not None:
                    self._conn.execute(
                        """
                        INSERT INTO active_pointers (
                            session_id, active_branch, active_commit_id, updated_at
                        ) VALUES (?, ?, ?, ?)
                        ON CONFLICT(session_id) DO UPDATE SET
                            active_branch = excluded.active_branch,
                            active_commit_id = excluded.active_commit_id,
                            updated_at = excluded.updated_at
                        """,
                        (
                            pointer.session_id,
                            pointer.active_branch,
                            pointer.active_commit_id,
                            pointer.updated_at,
                        ),
                    )
            self._cache_commit(commit)

    def integrity_check(self) -> tuple[str, list]:
        """Run SQLite PRAGMA integrity_check and foreign_key_check."""
        with self._lock:
            ic = self._conn.execute("PRAGMA integrity_check;").fetchone()[0]
            fk = self._conn.execute("PRAGMA foreign_key_check;").fetchall()
            return str(ic), [tuple(r) for r in fk]

    def backup_to(self, dest_path: str | Path) -> None:
        """Create a consistent online SQLite backup to dest_path."""
        with self._lock:
            dest_conn = sqlite3.connect(str(dest_path))
            try:
                self._conn.backup(dest_conn)
            finally:
                dest_conn.close()

    @staticmethod
    def _row_to_full_commit(row: sqlite3.Row) -> ContextCommit:
        return ContextCommit(
            commit_id=row["commit_id"],
            parent_commit_ids=json.loads(row["parent_commit_ids_json"]),
            timestamp=row["timestamp"],
            topic=row["topic"],
            session_id=row["session_id"],
            record_ids=json.loads(row["record_ids_json"]),
            verbatim_anchor_ids=json.loads(row["verbatim_anchor_ids_json"]),
            distilled_summary_ids=json.loads(row["distilled_summary_ids_json"]),
            pruned_ephemera_ids=json.loads(row["pruned_ephemera_ids_json"]),
            arbiter_decision_ids=json.loads(row["arbiter_decision_ids_json"]),
            token_stats=json.loads(row["token_stats_json"]),
            message=row["message"],
            is_merge=bool(row["is_merge"]),
            merge_metadata=json.loads(row["merge_metadata_json"]),
        )

    @staticmethod
    def _apply_delta(row: sqlite3.Row, parent: ContextCommit) -> ContextCommit:
        delta = json.loads(row["delta_json"])
        return ContextCommit(
            commit_id=row["commit_id"],
            parent_commit_ids=json.loads(row["parent_commit_ids_json"]),
            timestamp=row["timestamp"],
            topic=row["topic"],
            session_id=row["session_id"],
            record_ids=parent.record_ids + delta.get("r", []),
            verbatim_anchor_ids=parent.verbatim_anchor_ids + delta.get("a", []),
            distilled_summary_ids=parent.distilled_summary_ids + delta.get("s", []),
            pruned_ephemera_ids=parent.pruned_ephemera_ids + delta.get("e", []),
            arbiter_decision_ids=parent.arbiter_decision_ids + delta.get("d", []),
            token_stats=json.loads(row["token_stats_json"]),
            message=row["message"],
            is_merge=bool(row["is_merge"]),
            merge_metadata=json.loads(row["merge_metadata_json"]),
        )

    def get_commit(self, commit_id: str) -> ContextCommit | None:
        with self._lock:
            cached = self._commit_cache.get(commit_id)
            if cached is not None:
                self._commit_cache.move_to_end(commit_id)
                return cached

            chain: list[sqlite3.Row] = []
            curr_id: str | None = commit_id
            base_commit: ContextCommit | None = None

            while curr_id is not None:
                if curr_id in self._commit_cache:
                    base_commit = self._commit_cache[curr_id]
                    break
                row = self._conn.execute(
                    "SELECT * FROM commits WHERE commit_id = ?", (curr_id,)
                ).fetchone()
                if row is None:
                    return None
                mode = row["storage_mode"] if "storage_mode" in row.keys() else "full"
                if mode != "delta":
                    base_commit = self._row_to_full_commit(row)
                    self._cache_commit(base_commit)
                    break
                chain.append(row)
                parents = json.loads(row["parent_commit_ids_json"])
                curr_id = parents[0] if parents else None

            if base_commit is None:
                return None

            curr_obj = base_commit
            for row in reversed(chain):
                curr_obj = self._apply_delta(row, curr_obj)
                self._cache_commit(curr_obj)
            return curr_obj

    def list_commits(self, session_id: str) -> list[ContextCommit]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM commits WHERE session_id = ? ORDER BY rowid ASC",
                (session_id,),
            ).fetchall()
            by_id: dict[str, ContextCommit] = {}
            result: list[ContextCommit] = []
            for row in rows:
                mode = row["storage_mode"] if "storage_mode" in row.keys() else "full"
                if mode == "delta":
                    parents = json.loads(row["parent_commit_ids_json"])
                    parent = by_id.get(parents[0]) if parents else None
                    commit = (
                        self._apply_delta(row, parent)
                        if parent is not None
                        else self._row_to_full_commit(row)
                    )
                else:
                    commit = self._row_to_full_commit(row)
                by_id[commit.commit_id] = commit
                self._cache_commit(commit)
                result.append(commit)
            return result

    def save_branch(self, branch: Branch) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO branches (
                    session_id, name, head_commit_id, created_at, created_from_commit_id
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(session_id, name) DO UPDATE SET
                    head_commit_id = excluded.head_commit_id
                """,
                (
                    branch.session_id,
                    branch.name,
                    branch.head_commit_id,
                    branch.created_at,
                    branch.created_from_commit_id,
                ),
            )

    def get_branch(self, session_id: str, branch_name: str) -> Branch | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM branches WHERE session_id = ? AND name = ?",
                (session_id, branch_name),
            ).fetchone()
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
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM branches WHERE session_id = ? ORDER BY rowid ASC",
                (session_id,),
            ).fetchall()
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
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO active_pointers (
                    session_id, active_branch, active_commit_id, updated_at
                ) VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    active_branch = excluded.active_branch,
                    active_commit_id = excluded.active_commit_id,
                    updated_at = excluded.updated_at
                """,
                (
                    pointer.session_id,
                    pointer.active_branch,
                    pointer.active_commit_id,
                    pointer.updated_at,
                ),
            )

    def get_active_pointer(self, session_id: str) -> ActiveContextPointer | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM active_pointers WHERE session_id = ?", (session_id,)
            ).fetchone()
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
        missing = [rid for rid in rep_ids if rid not in self._rep_cache]
        if missing:
            chunk_size = 500
            for idx in range(0, len(missing), chunk_size):
                chunk = missing[idx : idx + chunk_size]
                placeholders = ",".join("?" for _ in chunk)
                rows = self._conn.execute(
                    f"SELECT * FROM compressed_representations WHERE rep_id IN ({placeholders}) ORDER BY rowid ASC",
                    chunk,
                ).fetchall()
                for row in rows:
                    rep = CompressedRepresentation(
                        rep_id=row["rep_id"],
                        record_id=row["record_id"],
                        memory_class=MemoryClass(row["memory_class"]),
                        compressed_content=row["compressed_content"],
                        topic=row["topic"],
                        token_count=int(row["token_count"]),
                        created_at=row["created_at"],
                        source_content_hash=row["source_content_hash"],
                        is_milestone_extraction=bool(row["is_milestone_extraction"]),
                    )
                    self._rep_cache[rep.rep_id] = rep
                    self._rep_cache.move_to_end(rep.rep_id)
                    if len(self._rep_cache) > self._CACHE_MAXSIZE:
                        self._rep_cache.popitem(last=False)

        result: list[CompressedRepresentation] = []
        for rid in rep_ids:
            rep = self._rep_cache.get(rid)
            if rep is not None:
                self._rep_cache.move_to_end(rid)
                result.append(rep)
        return result
