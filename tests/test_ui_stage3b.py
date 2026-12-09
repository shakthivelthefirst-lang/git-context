"""Stage 3B UI tests: Interactive DAG Explorer, layout, filters, ancestry, and scale."""

import time
import unittest

from gitcontext.engine import GitContextEngine
from gitcontext.models import ContextCommit, StreamRecord
from gitcontext.storage import SQLiteStorageBackend
# DAG graph rendering migrated to React Flow in Phase 6
from backend.services.dag_service import (
    build_dag_snapshot,
    compute_ancestors,
    compute_descendants,
    filter_dag_nodes,
)
# Page rendering migrated to React in Phase 6


class TestUIStage3B(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))

    def tearDown(self) -> None:
        self.engine.close()

    def test_empty_graph_and_single_root_commit(self) -> None:
        empty_snap = build_dag_snapshot(self.engine, "empty-dag")
        self.assertEqual(empty_snap.nodes, [])
        self.assertEqual(empty_snap.edges, [])

        c1 = self.engine.ingest(
            StreamRecord(
                session_id="root-only",
                role="user",
                content="Always preserve root constraints.",
                topic="core",
            )
        ).commit
        snap = build_dag_snapshot(self.engine, "root-only")
        self.assertEqual(len(snap.nodes), 1)
        self.assertEqual(len(snap.edges), 0)
        self.assertTrue(snap.nodes[0].is_head)
        self.assertEqual(snap.nodes[0].commit.commit_id, c1.commit_id)
        self.assertEqual(len(snap.nodes), 1)

    def test_linear_divergent_merge_ancestry_descendants_and_filters(self) -> None:
        sid = "dag-full"
        c1 = self.engine.ingest(
            StreamRecord(session_id=sid, role="user", content="Always validate.", topic="sec")
        ).commit
        c2 = self.engine.ingest(
            StreamRecord(session_id=sid, role="assistant", content="Milestone: schema.", topic="db")
        ).commit

        # Diverge onto feature branch
        self.engine.create_branch(sid, "feat", from_commit_id=c1.commit_id)
        self.engine.switch_branch(sid, "feat")
        c_feat = self.engine.ingest(
            StreamRecord(session_id=sid, role="assistant", content="Milestone: feat.", topic="ui")
        ).commit

        # Merge feat into main
        self.engine.switch_branch(sid, "main")
        merge_res = self.engine.merge_branches(sid, "feat", "main")
        self.assertTrue(merge_res.merged)
        c_merge = merge_res.merge_commit
        assert c_merge is not None

        snap = build_dag_snapshot(self.engine, sid)
        self.assertEqual(len(snap.nodes), 4)
        self.assertEqual(len(snap.edges), 4)  # c1->c2, c1->c_feat, c2->c_merge, c_feat->c_merge
        self.assertEqual(len(snap.branches), 2)

        # Ancestry & descendants
        anc = compute_ancestors(c_merge.commit_id, snap.nodes_by_id)
        self.assertEqual(anc, {c1.commit_id, c2.commit_id, c_feat.commit_id})
        desc = compute_descendants(c1.commit_id, snap.children_map)
        self.assertEqual(desc, {c2.commit_id, c_feat.commit_id, c_merge.commit_id})

        # Filters: branch, topic, hash search
        feat_nodes = filter_dag_nodes(snap, branch_filter="feat")
        self.assertEqual({n.commit.commit_id for n in feat_nodes}, {c1.commit_id, c_feat.commit_id})

        db_nodes = filter_dag_nodes(snap, topic_filter="db")
        self.assertEqual([n.commit.commit_id for n in db_nodes], [c2.commit_id])

        search_nodes = filter_dag_nodes(snap, hash_query=c_feat.commit_id[:8])
        self.assertEqual([n.commit.commit_id for n in search_nodes], [c_feat.commit_id])

        self.assertGreaterEqual(len(snap.edges), 3)

        # Ensure DAG inspection caused zero backend mutations
        ptr = self.engine.get_active_pointer(sid)
        self.assertEqual(ptr.active_branch, "main")
        self.assertEqual(ptr.active_commit_id, c_merge.commit_id)
        self.assertEqual(len(self.engine.list_commits(sid)), 4)

    def test_invalid_parent_reference_handled_gracefully(self) -> None:
        bad_commit = ContextCommit(
            commit_id="b" * 64,
            parent_commit_ids=["c" * 64],
            timestamp="2026-01-01T00:00:00Z",
            topic="broken",
            session_id="bad-parent",
            record_ids=[],
            verbatim_anchor_ids=[],
            distilled_summary_ids=[],
            pruned_ephemera_ids=[],
            arbiter_decision_ids=[],
            token_stats={},
        )
        self.engine.storage.save_commit(bad_commit)
        snap = build_dag_snapshot(self.engine, "bad-parent")
        self.assertEqual(len(snap.nodes), 1)
        self.assertEqual(len(snap.edges), 0)
        self.assertEqual(len(snap.missing_parent_warnings), 1)

    def test_dag_explorer_handles_500_commits_efficiently(self) -> None:
        sid = "scale-500"
        for i in range(500):
            self.engine.ingest(
                StreamRecord(
                    session_id=sid,
                    role="assistant",
                    content=f"Milestone {i}: step completed.",
                    topic=f"t-{i % 4}",
                )
            )
        t0 = time.perf_counter()
        snap = build_dag_snapshot(self.engine, sid)
        elapsed = time.perf_counter() - t0
        self.assertEqual(len(snap.nodes), 500)
        self.assertLess(elapsed, 3.0)


if __name__ == "__main__":
    unittest.main()
