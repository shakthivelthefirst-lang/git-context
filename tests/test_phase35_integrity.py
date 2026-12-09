"""Phase 3.5: Critical Data Integrity, Security, and Failure Handling Tests."""

import unittest

from gitcontext.config import GitContextConfig
from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend
from backend.services.overview_service import build_overview_snapshot
from backend.services.vcs_service import (
    build_system_metrics_snapshot,
    create_branch_safe,
    execute_merge_safe,
    execute_rollback_safe,
    preview_merge,
    switch_branch_safe,
)


class TestPhase35IntegrityAndSecurity(unittest.TestCase):
    def test_failed_merge_leaves_branch_heads_and_commits_unchanged(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            sid = "int-merge"
            base = engine.ingest(
                StreamRecord(session_id=sid, role="system", content="Base.", topic="db")
            ).commit
            engine.create_branch(sid, "b1", from_commit_id=base.commit_id)
            engine.switch_branch(sid, "b1")
            c_b1 = engine.ingest(
                StreamRecord(session_id=sid, role="user", content="Never use ORM.", topic="db")
            ).commit
            engine.switch_branch(sid, "main")
            c_main = engine.ingest(
                StreamRecord(session_id=sid, role="user", content="Always use ORM.", topic="db")
            ).commit

            before_count = len(engine.list_commits(sid))
            prev = preview_merge(engine, sid, "b1", "main")
            self.assertEqual(len(prev.conflicts), 1)
            self.assertEqual(len(engine.list_commits(sid)), before_count)

            res, err = execute_merge_safe(engine, sid, "b1", "main", resolutions={})
            self.assertIsNone(err)
            self.assertFalse(res.merged)
            self.assertEqual(len(engine.list_commits(sid)), before_count)
            self.assertEqual(engine.storage.get_branch(sid, "main").head_commit_id, c_main.commit_id)
            self.assertEqual(engine.storage.get_branch(sid, "b1").head_commit_id, c_b1.commit_id)
        finally:
            engine.close()

    def test_invalid_inputs_and_secret_non_exposure(self) -> None:
        cfg = GitContextConfig(
            llm_provider="groq",
            llm_api_key="gsk_phase35_secret_never_expose",
            llm_model="openai/gpt-oss-20b",
            database_url="postgresql://user:supersecretpass@localhost:5432/db",
        )
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"), config=cfg)
        try:
            _, err_br = create_branch_safe(engine, "s1", "bad branch!", None)
            self.assertIsNotNone(err_br)
            _, err_sw = switch_branch_safe(engine, "s1", "no-such-branch")
            self.assertIsNotNone(err_sw)
            _, err_rb = execute_rollback_safe(engine, "s1", "no-such-commit")
            self.assertIsNotNone(err_rb)

            ov = build_overview_snapshot(engine, "s1")
            sm = build_system_metrics_snapshot(engine, "s1")
            combined = " ".join(ov.system_health.values()) + " " + sm.connectivity_status + " " + sm.postgres_status
            self.assertNotIn("gsk_phase35_secret", combined)
            self.assertNotIn("supersecretpass", combined)
        finally:
            engine.close()

    def test_deep_dag_over_1100_commits_no_recursion_error(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            sid = "deep-dag"
            parent_ids: list[str] = []
            for i in range(1100):
                c = engine.vcs.create_commit(
                    session_id=sid,
                    topic="scale",
                    record_ids=[],
                    verbatim_anchor_ids=[],
                    distilled_summary_ids=[],
                    pruned_ephemera_ids=[],
                    arbiter_decision_ids=[],
                    token_stats={},
                    parent_commit_ids=parent_ids,
                    branch_name="main",
                )
                parent_ids = [c.commit_id]
            self.assertTrue(engine.validate_dag(sid))
            hist = engine.vcs.get_commit_history(parent_ids[0])
            self.assertEqual(len(hist), 1100)
            # Verify topological oldest-first ordering
            self.assertEqual(hist[0].parent_commit_ids, [])
            self.assertEqual(hist[-1].commit_id, parent_ids[0])
        finally:
            engine.close()

    def test_iterative_dfs_empty_and_unrelated_branches(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            self.assertTrue(engine.validate_dag("empty-dag-sess"))
            self.assertEqual(engine.vcs.get_commit_history(None), [])

            c1 = engine.vcs.create_commit(
                session_id="unrel-dag",
                topic="a",
                record_ids=[],
                verbatim_anchor_ids=[],
                distilled_summary_ids=[],
                pruned_ephemera_ids=[],
                arbiter_decision_ids=[],
                token_stats={},
                branch_name="main",
            )
            c2 = engine.vcs.create_commit(
                session_id="unrel-dag",
                topic="b",
                record_ids=[],
                verbatim_anchor_ids=[],
                distilled_summary_ids=[],
                pruned_ephemera_ids=[],
                arbiter_decision_ids=[],
                token_stats={},
                branch_name="independent",
            )
            self.assertTrue(engine.validate_dag("unrel-dag"))
            self.assertEqual(len(engine.vcs.get_commit_history(c1.commit_id)), 1)
            self.assertEqual(len(engine.vcs.get_commit_history(c2.commit_id)), 1)
        finally:
            engine.close()

    def test_conflict_detection_negative_cases_no_false_positives(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            pairs = [
                ("Always use ORM.", "Always use PostgreSQL."),
                ("Never use ORM.", "Never use caching."),
                ("Always enable TLS.", "Never use ORM."),
                ("Always log audit events.", "Never log raw secrets."),
            ]
            for idx, (t1, t2) in enumerate(pairs):
                sid = f"neg-{idx}"
                engine.ingest_batch(
                    [
                        StreamRecord(session_id=sid, role="user", content=t1, topic="policy"),
                        StreamRecord(session_id=sid, role="user", content=t2, topic="policy"),
                    ]
                )
                rep = engine.verify_anchor_integrity(sid)
                self.assertEqual(rep.conflicts, [], msg=f"False positive for: {t1} vs {t2}")
                self.assertEqual(rep.valid_anchors, 2)
        finally:
            engine.close()


if __name__ == "__main__":
    unittest.main()
