"""Unit tests for persistent storage and separation of original vs compressed data."""

import tempfile
import unittest
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import MemoryClass, StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestPersistentStorage(unittest.TestCase):
    def test_memory_survives_restart_and_separates_original_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "gitcontext_test.db"

            # First run: ingest records and close engine.
            engine1 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            engine1.ingest_batch(
                [
                    StreamRecord(
                        session_id="persist-1",
                        role="system",
                        content="Strictly follow PEP 8 and never expose API keys in logs.",
                        topic="rules",
                    ),
                    StreamRecord(
                        session_id="persist-1",
                        role="assistant",
                        content=(
                            "Objective: build persistent SQLite storage. "
                            "Decision: separate original_records from compressed_representations "
                            "so raw payloads remain auditable without inflating active prompts."
                        ),
                        topic="storage",
                    ),
                    StreamRecord(
                        session_id="persist-1",
                        role="tool",
                        content="Listing directory...\nfile1.py\nfile2.py\nStatus: schema created.",
                        topic="storage",
                    ),
                ]
            )
            engine1.close()

            # Second run: reopen from same SQLite file (simulating app restart).
            engine2 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                originals = engine2.get_original_records("persist-1")
                decisions = engine2.get_arbiter_decisions("persist-1")
                nodes = engine2.get_context_nodes("persist-1")
                reconstructed = engine2.reconstruct_session("persist-1")

                self.assertEqual(len(originals), 3)
                self.assertEqual(len(decisions), 3)
                self.assertEqual(len(nodes), 3)
                # Verify DAG parent linking across same-topic nodes.
                storage_nodes = [n for n in nodes if n.topic == "storage"]
                self.assertEqual(len(storage_nodes), 2)
                self.assertEqual(storage_nodes[1].parent_id, storage_nodes[0].node_id)
                self.assertEqual(
                    storage_nodes[1].commit_parent_hashes, [storage_nodes[0].node_id]
                )

                # Verify exact anchor and reconstructed summary survive restart.
                self.assertIn(
                    "Strictly follow PEP 8 and never expose API keys in logs.",
                    reconstructed,
                )
                self.assertIn("Status: schema created.", reconstructed)

                # Garbage-collect ephemera and confirm audit decisions remain intact.
                purged = engine2.purge_ephemera("persist-1")
                self.assertEqual(purged, 1)
                self.assertEqual(len(engine2.get_arbiter_decisions("persist-1")), 3)
                ephemera_left = engine2.storage.get_representations(
                    "persist-1", memory_class=MemoryClass.PRUNED_EPHEMERA
                )
                self.assertEqual(len(ephemera_left), 0)
            finally:
                engine2.close()


if __name__ == "__main__":
    unittest.main()
