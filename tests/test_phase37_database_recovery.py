"""Phase 3.7 tests: SQLite WAL recovery, integrity_check, backup/restore, and damaged DB."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestPhase37DatabaseRecovery(unittest.TestCase):
    def test_wal_recovery_integrity_check_and_online_backup_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "primary.db"
            backup_path = Path(tmpdir) / "backup.db"

            e1 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            sid = "recov-sess"
            e1.ingest(
                StreamRecord(session_id=sid, role="user", content="Always preserve backups.", topic="ops")
            )
            e1.ingest(
                StreamRecord(session_id=sid, role="assistant", content="Milestone: backup ready.", topic="ops")
            )
            ic, fk = e1.storage.integrity_check()
            self.assertEqual(ic, "ok")
            self.assertEqual(fk, [])

            e1.storage.backup_to(backup_path)
            e1.close()

            # Verify restored backup independently
            e_bak = GitContextEngine(storage=SQLiteStorageBackend(backup_path))
            try:
                ic_b, fk_b = e_bak.storage.integrity_check()
                self.assertEqual(ic_b, "ok")
                self.assertEqual(fk_b, [])
                self.assertEqual(len(e_bak.list_commits(sid)), 2)
                self.assertIn("Always preserve backups.", e_bak.reconstruct_session(sid))
            finally:
                e_bak.close()

    def test_damaged_database_file_raises_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_db = Path(tmpdir) / "corrupt.db"
            bad_db.write_bytes(b"NOT A VALID SQLITE DATABASE HEADER" * 10)
            with self.assertRaises(sqlite3.DatabaseError):
                GitContextEngine(storage=SQLiteStorageBackend(bad_db))


if __name__ == "__main__":
    unittest.main()
