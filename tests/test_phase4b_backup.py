import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from nexus_ai.store import Store

class BackupTests(unittest.TestCase):
    def test_backup_includes_wal_commits_and_restores(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'live.db'; out=Path(tmp)/'backups'
            s=Store(db)
            try:
                s._conn.execute('PRAGMA journal_mode=WAL')
                s.log('before_snapshot', {'a':1})
                result=subprocess.run([sys.executable,'scripts/backup.py',str(db),str(out)],
                                      capture_output=True,text=True,check=True)
                snapshots=list(out.glob('*/live.db'))
                self.assertEqual(len(snapshots),1,result.stdout)
                connection=sqlite3.connect(snapshots[0])
                try:
                    self.assertEqual(connection.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                    self.assertEqual(connection.execute('SELECT kind FROM audit_events').fetchone()[0],'before_snapshot')
                finally: connection.close()
                export=json.loads((snapshots[0].parent/'audit_export.json').read_text())
                self.assertEqual(export['counts']['audit_events'],1)
            finally: s.close()

if __name__ == '__main__': unittest.main()
