import os
import tempfile
import threading
import unittest
import urllib.request
import json
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from nexus_ai.archive_status import archive_status
from nexus_ai.history_store import HistoryStore
from nexus_ai.market_data import Bar

class StatusTests(unittest.TestCase):
    def test_absent_not_created_and_unreadable(self):
        with tempfile.TemporaryDirectory() as d:
            path=str(Path(d)/'missing.db')
            self.assertEqual(archive_status(None)['status'],'NOT_CONFIGURED')
            self.assertEqual(archive_status(path)['status'],'ARCHIVE_NOT_FOUND')
            self.assertFalse(Path(path).exists())
            Path(path).write_text('not sqlite')
            self.assertEqual(archive_status(path)['status'],'ARCHIVE_UNREADABLE')
    def test_real_http_status_read_only_and_labelled(self):
        from nexus_ai.server import Handler
        from security_fixture import install
        reader, _ = install(self)
        with tempfile.TemporaryDirectory() as d:
            path=str(Path(d)/'history.db'); db=HistoryStore(path)
            ts=datetime(2025,1,1,tzinfo=timezone.utc)
            b=Bar('BTCUSDT.SPOT',ts,100,102,99,101,20,source='SYNTHETIC_REPLAY')
            db.append_bars('BTCUSDT.SPOT','SYNTHETIC_REPLAY',3600,[b],classification='SYNTHETIC_REPLAY',received_at=ts+timedelta(hours=1))
            old=os.environ.get('NEXUS_HISTORY_DB'); os.environ['NEXUS_HISTORY_DB']=path
            server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            try:
                with urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:%d/api/data/archive-status'%server.server_port, headers={'X-Api-Token':reader})) as r:
                    result=json.load(r)
                self.assertEqual(result['status'],'ARCHIVE_READABLE')
                self.assertEqual(result['datasets'][0]['classification'],'SYNTHETIC_REPLAY')
                self.assertEqual(result['worker_liveness'],'UNKNOWN')
                self.assertEqual(result['archive_resolutions'],0)
            finally:
                server.shutdown(); server.server_close(); thread.join(); db.close()
                if old is None: os.environ.pop('NEXUS_HISTORY_DB',None)
                else: os.environ['NEXUS_HISTORY_DB']=old

if __name__ == '__main__': unittest.main()
