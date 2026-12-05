"""Local dashboard security checks; jsdom is an optional test-only dependency."""
import os
import shutil
import subprocess
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from security_fixture import install

ROOT=Path(__file__).resolve().parent.parent

class DashboardSecurity(unittest.TestCase):
    def test_no_dynamic_markup_or_dynamic_links(self):
        js=(ROOT/'static/dashboard.js').read_text()
        html=(ROOT/'static/index.html').read_text()
        for sink in ('innerHTML','outerHTML','insertAdjacentHTML','document.write','eval(', 'new Function'):
            self.assertNotIn(sink,js)
        self.assertNotIn('<script>',html)
        self.assertIn('textContent',js)
        self.assertIn('url.origin !== window.location.origin',js)
        self.assertNotIn('localStorage',js)
        self.assertNotIn('sessionStorage',js)

    def test_dom_injection_and_access_controls(self):
        if not shutil.which('node'):
            self.skipTest('node and jsdom 26 required for DOM integration test')
        check=subprocess.run(['node','-e',"require('jsdom')"],cwd=ROOT,capture_output=True)
        if check.returncode:
            self.skipTest('jsdom 26 required; see docs for test-only installation')
        result=subprocess.run(['node','tests/dashboard_security.js'],cwd=ROOT,capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('security checks passed',result.stdout)

    def test_read_only_archive_does_not_initialize_or_write(self):
        import sqlite3
        import tempfile
        from nexus_ai.history_store import HistoryStore
        from nexus_ai.accountability import PredictionLedger
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'archive.db'
            writer=HistoryStore(path); writer.close()
            archive=HistoryStore(path,readonly=True)
            try:
                with self.assertRaises(sqlite3.OperationalError):
                    archive._conn.execute("CREATE TABLE should_not_exist(id INTEGER)")
                PredictionLedger(archive,initialize=False)
                with self.assertRaises(sqlite3.OperationalError):
                    archive._conn.execute("SELECT * FROM archived_predictions").fetchall()
            finally: archive.close()

    def test_server_roles_and_security_headers(self):
        from nexus_ai.server import Handler, ENGINE
        reader,operator=install(self)
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        worker=threading.Thread(target=server.serve_forever,daemon=True); worker.start()
        self.addCleanup(worker.join); self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        base='http://127.0.0.1:%s'%server.server_port
        with urllib.request.urlopen(base+'/') as r:
            self.assertIn("script-src 'self'",r.headers['Content-Security-Policy'])
            self.assertIn("frame-ancestors 'none'",r.headers['Content-Security-Policy'])
            self.assertEqual(r.headers['Cache-Control'],'no-store')
        with urllib.request.urlopen(base+'/dashboard.js') as r:self.assertIn('text/javascript',r.headers['Content-Type'])
        def request(path,token=None,method='GET',body=None):
            headers={'X-Api-Token':token} if token else {}
            if body is not None:headers['Content-Type']='application/json'
            req=urllib.request.Request(base+path,headers=headers,method=method,data=body)
            try:
                with urllib.request.urlopen(req) as resp:return resp.status
            except urllib.error.HTTPError as e:return e.code
        self.assertEqual(request('/api/state'),401)
        self.assertEqual(request('/api/state','wrong'),401)
        self.assertEqual(request('/api/state',reader),200)
        self.assertEqual(request('/api/lab?instrument_id=EURUSD.SPOT',reader),403)
        self.assertEqual(request('/api/discovery',reader),403)
        before=ENGINE.store._conn.execute('SELECT COUNT(*) FROM portfolio_snapshots').fetchone()[0]
        self.assertEqual(request('/api/portfolio',reader),200)
        self.assertEqual(request('/api/portfolio/advanced',reader),200)
        self.assertEqual(ENGINE.store._conn.execute('SELECT COUNT(*) FROM portfolio_snapshots').fetchone()[0],before)
        self.assertEqual(request('/api/cycle',reader,'POST',b'{}'),403)
        self.assertEqual(request('/api/cycle',operator,'POST',b'{}'),200)
        self.assertEqual(request('/api/live/connect',operator,'POST',b'{}'),403)

if __name__=='__main__':unittest.main()
