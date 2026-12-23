"""Local staging security and snapshot tests; not a deployment audit."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from nexus_ai.history_store import HistoryStore
from scripts.staging_backup import backup

class StagingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.root.chmod(0o700)
        self.reader='R'*48; self.operator='O'*48
        for name,token in [('reader',self.reader),('operator',self.operator)]:
            p=self.root/name; p.write_text(token); p.chmod(0o600)
        self.archive=self.root/'history.db'; h=HistoryStore(self.archive); h.close(); self.archive.chmod(0o600)
        self.env={'NEXUS_ENV':'staging','NEXUS_DB':str(self.root/'ledger.db'), 'NEXUS_HISTORY_DB':str(self.archive),
                  'NEXUS_STAGING_READER_TOKEN_FILE':str(self.root/'reader'),
                  'NEXUS_STAGING_OPERATOR_TOKEN_FILE':str(self.root/'operator')}
    def tearDown(self): self.tmp.cleanup()
    def test_startup_rejects_bad_credentials_and_production(self):
        env=os.environ.copy(); env.update(self.env)
        ok=subprocess.run([sys.executable,'-c','import nexus_ai.server'],env=env,capture_output=True,text=True)
        self.assertEqual(ok.returncode,0,ok.stderr)
        (self.root/'reader').chmod(0o644)
        bad=subprocess.run([sys.executable,'-c','import nexus_ai.server'],env=env,capture_output=True,text=True)
        self.assertNotEqual(bad.returncode,0)
        self.assertNotIn(self.reader,bad.stderr)
        env['NEXUS_ENV']='production'
        self.assertEqual(subprocess.run([sys.executable,'-c','import nexus_ai.server'],env=env,capture_output=True,text=True).returncode,0, 'production environment must import successfully')
    def test_token_roles_body_cors_and_audit(self):
        from nexus_ai.server import Handler, ENGINE
        with patch.dict(os.environ,self.env):
            server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            url='http://127.0.0.1:%d'%server.server_port
            def req(path,method='GET',token=None,data=None):
                headers={}
                if token: headers['X-Api-Token']=token
                if data is not None: headers['Content-Type']='application/json'
                request=urllib.request.Request(url+path,data=data,headers=headers,method=method)
                try:
                    with urllib.request.urlopen(request) as r:return r.status,dict(r.headers)
                except urllib.error.HTTPError as e:return e.code,dict(e.headers)
            try:
                self.assertEqual(req('/api/health')[0],401)
                self.assertEqual(req('/api/health',token='bad')[0],401)
                code,headers=req('/api/health?secret=not-logged',token=self.reader)
                self.assertEqual(code,200); self.assertNotIn('Access-Control-Allow-Origin',headers)
                self.assertEqual(req('/api/audit',token=self.reader)[0],403)
                self.assertEqual(req('/api/predictions/archive/resolve','POST',self.reader,b'{}')[0],403)
                self.assertEqual(req('/api/predictions/archive/resolve','POST',self.operator,b'{bad')[0],400)
                self.assertEqual(req('/api/predictions/archive/resolve','POST',self.operator,b'{"after_rowid": true}')[0],400)
                self.assertEqual(req('/api/predictions/archive/resolve','POST',self.operator,b'{}')[0],200)
                self.assertEqual(req('/api/live/order','POST',self.operator,b'{}')[0],403)
                self.assertEqual(req('/api/live/authorise','POST',self.operator,b'{}')[0],403)
                self.assertEqual(req('/api/health','OPTIONS')[0],403)
                logs=str(ENGINE.store.recent_audit(100))
                self.assertGreater(ENGINE.store._conn.execute("SELECT COUNT(*) FROM audit_events WHERE kind='staging_access'").fetchone()[0],0)
                self.assertNotIn(self.reader,logs); self.assertNotIn(self.operator,logs); self.assertNotIn('not-logged',logs)
            finally: server.shutdown(); server.server_close(); thread.join()
    def test_snapshot_no_overwrite_private_and_reopen(self):
        path=self.root/'backup.db'
        with patch.dict(os.environ,self.env):
            result=backup(self.archive,path)
            self.assertEqual(result['status'],'LOCAL_SNAPSHOT_REOPENED')
            self.assertEqual(result['verification']['integrity_check'],['ok'])
            self.assertEqual(path.stat().st_mode & 0o077,0)
            with self.assertRaises(FileExistsError): backup(self.archive,path)
        self.assertTrue(path.exists())
    def test_staging_main_binds_only_loopback(self):
        from nexus_ai import server
        class FakeServer:
            address=None
            def __init__(self,address,handler): FakeServer.address=address
            def serve_forever(self): pass
            def server_close(self): pass
        with patch.dict(os.environ,self.env), patch.object(server,'ThreadingHTTPServer',FakeServer):
            previous=os.umask(0o077)
            try: server.main()
            finally: os.umask(previous)
        self.assertEqual(FakeServer.address[0],'127.0.0.1')

    def test_reject_symlink_and_equal_tokens(self):
        from nexus_ai.staging_security import validate_staging
        with patch.dict(os.environ,self.env):
            link=self.root/'link'; link.symlink_to(self.root/'reader')
            os.environ['NEXUS_STAGING_READER_TOKEN_FILE']=str(link)
            with self.assertRaises(ValueError): validate_staging()
            os.environ['NEXUS_STAGING_READER_TOKEN_FILE']=str(self.root/'reader')
            (self.root/'operator').write_text(self.reader)
            with self.assertRaises(ValueError): validate_staging()

if __name__=='__main__': unittest.main()
