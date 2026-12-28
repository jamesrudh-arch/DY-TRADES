"""Real Chromium local integration. Optional test-only browser dependencies."""
import json
import os
import secrets
import shutil
import socket
import sqlite3
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from nexus_ai.store import Store

ROOT=Path(__file__).resolve().parent.parent
PAYLOAD='<img src=x onerror="window.__attack=1"><svg onload="window.__attack=2"></svg><script>window.__attack=3</script><a href="javascript:window.__attack=4">click</a>'

class RealBrowserSecurity(unittest.TestCase):
    def test_real_chromium_against_local_server(self):
        browser=os.environ.get('DY_TEST_CHROMIUM')
        if not browser or not Path(browser).is_file() or not shutil.which('node'):
            self.skipTest('set DY_TEST_CHROMIUM and install playwright-core to run real browser integration')
        check=subprocess.run(['node','-e',"require('playwright-core')"],cwd=ROOT,capture_output=True)
        if check.returncode:
            self.skipTest('playwright-core test-only package required')
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); root.chmod(0o700)
            reader=secrets.token_urlsafe(48); operator=secrets.token_urlsafe(48)
            for name,value in [('reader',reader),('operator',operator)]:
                p=root/name; p.write_text(value); p.chmod(0o600)
            ledger=root/'ledger.db'; store=Store(ledger)
            store.save_prediction('browser-test',{'instrument_id':PAYLOAD,'side':'BUY','description':PAYLOAD})
            store.close(); ledger.chmod(0o600)
            with socket.socket() as s:
                s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
            env=dict(os.environ,NEXUS_ENV='development',PORT=str(port),NEXUS_DB=str(ledger),
                NEXUS_STAGING_READER_TOKEN_FILE=str(root/'reader'),NEXUS_STAGING_OPERATOR_TOKEN_FILE=str(root/'operator'))
            env.pop('NEXUS_BIND_HOST',None)
            process=subprocess.Popen([shutil.which('python3'),'-u','-m','nexus_ai.server'],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                for _ in range(100):
                    if process.poll() is not None:self.fail('local server failed before binding')
                    try:
                        with socket.create_connection(('127.0.0.1',port),timeout=.1):break
                    except OSError:time.sleep(.05)
                else:self.fail('local server did not bind')
                env.update(DY_TEST_ORIGIN='http://127.0.0.1:%d'%port,DY_TEST_READER=reader,DY_TEST_OPERATOR=operator)
                run=subprocess.run(['node','tests/dashboard_browser.js'],cwd=ROOT,env=env,capture_output=True,text=True,timeout=90)
                output=run.stdout+run.stderr
                self.assertFalse(reader in output or operator in output,'browser output exposed a test credential')
                safe_output=output.replace(reader,'[redacted]').replace(operator,'[redacted]')
                self.assertEqual(run.returncode,0,safe_output)
                result=json.loads(run.stdout.strip().splitlines()[-1])
                self.assertEqual(result['tests'],'PASS')
                self.assertTrue(result['sandbox_enabled']); self.assertFalse(result['web_security_disabled'])
                self.assertEqual(result['unexpected_console_errors'],0)
                print('Real Chromium local result:',json.dumps(result,sort_keys=True))
            finally:
                process.terminate(); stdout,stderr=process.communicate(timeout=10)
                self.assertFalse(reader.encode() in stdout+stderr or operator.encode() in stdout+stderr,
                                 'server output exposed a test credential')
            db=sqlite3.connect(ledger)
            try:
                # Outbox-local mode (no SUPABASE_DB_URL): events land in the
                # SQLite outbox; the audit_events table exists only in the
                # durable (Supabase) mode.
                rows=db.execute("SELECT payload FROM outbox WHERE kind='audit_event'").fetchall()
                logs=str(rows)
                self.assertFalse(reader in logs or operator in logs,'audit exposed a test credential')
                self.assertTrue(any('staging_access' in r[0] for r in rows),
                                'expected staging_access audit events in the outbox')
                # No order events may have been written by the browser session.
                self.assertEqual(db.execute("SELECT COUNT(*) FROM outbox WHERE kind='order'").fetchone()[0],0)
            finally:db.close()

if __name__=='__main__':unittest.main()
