"""Fail-closed defaults and a real local staging subprocess; no hosted deployment."""
import http.client
import json
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from nexus_ai.history_store import HistoryStore

class LocalServerAcceptance(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name); self.root.chmod(0o700)
        self.reader=secrets.token_urlsafe(48); self.operator=secrets.token_urlsafe(48)
        for name,token in [('reader',self.reader),('operator',self.operator)]:
            p=self.root/name; p.write_text(token); p.chmod(0o600)
        self.archive=self.root/'history.db'; h=HistoryStore(self.archive); h.close(); self.archive.chmod(0o600)
        with socket.socket() as s: s.bind(('127.0.0.1',0)); self.port=s.getsockname()[1]
        self.env=os.environ.copy(); self.env.update({'NEXUS_ENV':'staging','PORT':str(self.port),
            'NEXUS_DB':str(self.root/'ledger.db'),'NEXUS_HISTORY_DB':str(self.archive),
            'NEXUS_STAGING_READER_TOKEN_FILE':str(self.root/'reader'),
            'NEXUS_STAGING_OPERATOR_TOKEN_FILE':str(self.root/'operator')})
        self.env.pop('NEXUS_BIND_HOST',None)
    def tearDown(self): self.temp.cleanup()
    def start(self):
        p=subprocess.Popen([sys.executable,'-u','-m','nexus_ai.server'],env=self.env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        for _ in range(100):
            if p.poll() is not None: self.fail('server exited before binding: '+p.stderr.read().decode())
            try:
                with socket.create_connection(('127.0.0.1',self.port),timeout=.1): return p
            except OSError: time.sleep(.05)
        p.terminate(); p.wait(); self.fail('server did not bind')
    def request(self,method,path,token=None,body=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=5); headers={}
        if token: headers['X-Api-Token']=token
        if body is not None: headers['Content-Type']='application/json'
        conn.request(method,path,body=body,headers=headers); r=conn.getresponse(); data=r.read(); code=r.status
        conn.close(); return code,data
    def stop(self,p):
        p.terminate(); out,err=p.communicate(timeout=10)
        self.assertNotIn(self.reader.encode(),out+err); self.assertNotIn(self.operator.encode(),out+err)
    def test_actual_process_permissions_and_restart(self):
        p=self.start()
        try:
            with self.assertRaises(OSError):
                socket.create_connection(('127.0.0.2',self.port),timeout=1)
            self.assertEqual(self.request('GET','/api/health')[0],401)
            self.assertEqual(self.request('GET','/api/health','wrong')[0],401)
            self.assertEqual(self.request('GET','/api/health',self.reader)[0],200)
            code,data=self.request('GET','/api/data/archive-status',self.reader)
            self.assertEqual(code,200)
            stages=json.loads(data)['acceptance_stages']
            self.assertEqual(stages['verified_coverage'],'UNVERIFIED')
            self.assertEqual(stages['verified_real_prediction_resolution'],'NOT_ENABLED')
            self.assertEqual(self.request('POST','/api/predictions/archive/resolve',self.reader,b'{}')[0],403)
            self.assertEqual(self.request('POST','/api/predictions/archive/resolve',self.operator,b'{}')[0],200)
            self.assertEqual(self.request('POST','/api/predictions/archive/resolve',self.operator,b'{' )[0],400)
            self.assertEqual(self.request('POST','/api/predictions/archive/resolve',self.operator,b' ' * 16385)[0],400)
            self.assertEqual(self.request('POST','/api/live/order',self.operator,b'{}')[0],403)
            self.assertEqual(self.request('GET','/api/audit',self.operator)[0],403)
        finally:self.stop(p)
        p=self.start()
        try:self.assertEqual(self.request('GET','/api/health',self.reader)[0],200)
        finally:self.stop(p)
        conn=sqlite3.connect(self.root/'ledger.db')
        try:
            rows=conn.execute("SELECT payload FROM outbox WHERE kind='audit_event'").fetchall()
            kinds = __import__('json').loads(rows[0][0]) if rows else {}
            rows = [r for r in rows if __import__('json').loads(r[0]).get('kind') == 'staging_access']
            self.assertGreaterEqual(len(rows),9)
            self.assertNotIn(self.reader,str(rows)); self.assertNotIn(self.operator,str(rows))
        finally:conn.close()
    def test_default_development_missing_credentials_fails_closed(self):
        self.env['NEXUS_ENV']='development'; self.env['NEXUS_DB']=':memory:'
        self.env.pop('NEXUS_STAGING_READER_TOKEN_FILE'); self.env.pop('NEXUS_STAGING_OPERATOR_TOKEN_FILE')
        p=self.start()
        try:
            self.assertEqual(self.request('GET','/api/health')[0],200)
            self.assertEqual(self.request('GET','/api/state')[0],401)
            self.assertEqual(self.request('POST','/api/cycle',body=b'{}')[0],401)
            self.assertEqual(self.request('POST','/api/cycle','wrong',b'{}')[0],401)
        finally:self.stop(p)
        self.env['NEXUS_STAGING_READER_TOKEN_FILE']=str(self.root/'reader')
        self.env['NEXUS_STAGING_OPERATOR_TOKEN_FILE']=str(self.root/'operator')
        p=self.start()
        try:
            self.assertEqual(self.request('GET','/api/state',self.reader)[0],200)
            self.assertEqual(self.request('POST','/api/cycle',self.reader,b'{}')[0],403)
            self.assertEqual(self.request('POST','/api/cycle',self.operator,b'{"invalid":true}')[0],400)
            self.assertEqual(self.request('POST','/api/live/connect',self.operator,b'{}')[0],403)
        finally:self.stop(p)

    def test_development_kill_switch_survives_actual_server_restart(self):
        self.env['NEXUS_ENV']='development'
        p=self.start()
        try:
            self.assertEqual(self.request('POST','/api/kill-switch',self.operator,b'{"active":true}')[0],200)
            self.assertTrue(json.loads(self.request('GET','/api/state',self.reader)[1])['kill_switch_active'])
        finally:self.stop(p)
        p=self.start()
        try:
            self.assertTrue(json.loads(self.request('GET','/api/state',self.reader)[1])['kill_switch_active'])
            self.assertEqual(self.request('POST','/api/kill-switch',self.operator,b'{"active":false,"confirm":"CONFIRM"}')[0],200)
        finally:self.stop(p)
        p=self.start()
        try:self.assertFalse(json.loads(self.request('GET','/api/state',self.reader)[1])['kill_switch_active'])
        finally:self.stop(p)

    def test_invalid_bind_and_missing_secret_fail_startup(self):
        env=dict(self.env); env['NEXUS_BIND_HOST']='0.0.0.0'
        result=subprocess.run([sys.executable,'-m','nexus_ai.server'],env=env,capture_output=True,timeout=10)
        self.assertNotEqual(result.returncode,0)
        env=dict(self.env); (self.root/'reader').chmod(0o644)
        result=subprocess.run([sys.executable,'-m','nexus_ai.server'],env=env,capture_output=True,timeout=10)
        self.assertNotEqual(result.returncode,0); self.assertNotIn(self.reader.encode(),result.stderr)
        (self.root/'reader').unlink()
        result=subprocess.run([sys.executable,'-m','nexus_ai.server'],env=env,capture_output=True,timeout=10)
        self.assertNotEqual(result.returncode,0)
    def test_custom_public_server_handler_rejects(self):
        from nexus_ai.server import Handler
        from unittest.mock import Mock
        h=object.__new__(Handler); h.connection=Mock(); h.connection.getsockname.return_value=('0.0.0.0',8000)
        h.client_address=('127.0.0.1',123); h._json=Mock(); h.headers={}
        with patch.dict(os.environ,{'NEXUS_ENV':'development'}):
            self.assertFalse(h._staging_authorized('GET','/api/health'))
            h._json.assert_called_once_with({'error':'forbidden'},403)

if __name__=='__main__': unittest.main()
