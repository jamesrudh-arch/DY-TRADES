"""Local synthetic encryption/recovery tests do not prove independent control."""
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from nexus_ai.engine import NexusEngine
from nexus_ai.market_data import Quote
from nexus_ai.risk import OrderIntent
from nexus_ai.store import Store
from scripts.paper_recovery import snapshot
from scripts.encrypted_paper_recovery import encrypt, decrypt, rotate

class EncryptedRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.store=Store(self.root/'live.db'); (self.root/'live.db').chmod(0o600)
        self.engine=NexusEngine(self.store)
        self.quote=Quote('EURUSD.SPOT',1.08,1.0801,datetime(2025,1,1,tzinfo=timezone.utc),1,'SYNTHETIC_REPLAY')
        self.engine.paper.submit(OrderIntent('id','paper-champion-momentum','EURUSD.SPOT','BUY',1000),self.quote)
        self.engine.set_kill_switch(True)
        self.env=patch.dict(os.environ,{'NEXUS_ENV':'staging'});self.env.start()
        self.key=self.root/'key';self.key.write_bytes(os.urandom(32));self.key.chmod(0o600)
        self.snap=self.root/'snapshot.db';self.info=snapshot(self.root/'live.db',self.snap)
        self.cipher=self.root/'cipher'; self.target=self.root/'restore.db'

    def tearDown(self):
        self.env.stop();self.store.close();self.tmp.cleanup()

    def test_roundtrip_no_overwrite_and_state(self):
        result=encrypt(self.snap,self.cipher,self.key)
        self.assertEqual(result['sha256'],self.info['sha256'])
        self.assertNotEqual(self.cipher.read_bytes(),self.snap.read_bytes())
        restored=decrypt(self.cipher,self.target,self.key,self.info['sha256'])
        self.assertEqual(restored['last_event_hash'],self.info['last_event_hash'])
        self.assertTrue(restored['kill_switch_active']);self.assertEqual(restored['orders'],1)
        self.assertEqual(self.snap.read_bytes(),self.target.read_bytes())
        with self.assertRaises(FileExistsError):decrypt(self.cipher,self.target,self.key,self.info['sha256'])
        with self.assertRaises(FileExistsError):encrypt(self.snap,self.cipher,self.key)

    def test_corruption_truncation_wrong_key_digest_and_interruption(self):
        encrypt(self.snap,self.cipher,self.key); original=self.cipher.read_bytes()
        wrong=self.root/'wrong';wrong.write_bytes(os.urandom(32));wrong.chmod(0o600)
        with self.assertRaises(ValueError):decrypt(self.cipher,self.target,wrong,self.info['sha256'])
        with self.assertRaises(ValueError):decrypt(self.cipher,self.target,self.key,'0'*64)
        for data in (original[:-1], original[:-1]+bytes([original[-1]^1]), b'incomplete'):
            self.cipher.write_bytes(data)
            with self.assertRaises(ValueError):decrypt(self.cipher,self.target,self.key,self.info['sha256'])
            self.assertFalse(self.target.exists())
        self.cipher.write_bytes(original)
        with patch('scripts.encrypted_paper_recovery._publish', side_effect=OSError('injected')):
            with self.assertRaises(OSError):decrypt(self.cipher,self.target,self.key,self.info['sha256'])
        self.assertFalse(self.target.exists());self.assertEqual(list(self.root.glob('.paper-decrypted-*')),[])
        self.assertEqual(decrypt(self.cipher,self.target,self.key,self.info['sha256'])['sha256'],self.info['sha256'])

    def test_rotate_preserves_original_and_requires_new_key(self):
        encrypt(self.snap,self.cipher,self.key)
        original=self.cipher.read_bytes()
        new_key=self.root/'new-key';new_key.write_bytes(os.urandom(32));new_key.chmod(0o600)
        rotated=self.root/'rotated'
        with self.assertRaises(ValueError): rotate(self.cipher,rotated,self.key,self.key,self.info['sha256'])
        with self.assertRaises(ValueError): rotate(self.cipher,rotated,new_key,self.key,self.info['sha256'])
        self.assertFalse(rotated.exists())
        info=rotate(self.cipher,rotated,self.key,new_key,self.info['sha256'])
        self.assertEqual(info['last_event_hash'],self.info['last_event_hash'])
        self.assertEqual(self.cipher.read_bytes(),original)
        self.assertNotEqual(rotated.read_bytes(),original)
        with self.assertRaises(ValueError): decrypt(rotated,self.target,self.key,self.info['sha256'])
        self.assertFalse(self.target.exists())
        self.assertEqual(decrypt(rotated,self.target,new_key,self.info['sha256'])['sha256'],self.info['sha256'])
        with self.assertRaises(FileExistsError): rotate(self.cipher,rotated,self.key,new_key,self.info['sha256'])

    def test_rotation_fault_never_publishes_new_ciphertext(self):
        encrypt(self.snap,self.cipher,self.key)
        new_key=self.root/'new-key';new_key.write_bytes(os.urandom(32));new_key.chmod(0o600)
        rotated=self.root/'rotated'
        with patch('scripts.encrypted_paper_recovery.verify',side_effect=ValueError('injected')):
            with self.assertRaises(ValueError): rotate(self.cipher,rotated,self.key,new_key,self.info['sha256'])
        self.assertFalse(rotated.exists());self.assertEqual(list(self.root.glob('.paper-rotation-check-*')),[])
        with patch('scripts.encrypted_paper_recovery._publish',side_effect=OSError('injected')):
            with self.assertRaises(OSError): rotate(self.cipher,rotated,self.key,new_key,self.info['sha256'])
        self.assertFalse(rotated.exists());self.assertEqual(list(self.root.glob('.paper-rotated-*')),[])
        self.assertTrue(self.cipher.exists())

    def test_key_permissions_and_nonstaging(self):
        self.key.chmod(0o644)
        with self.assertRaises(ValueError):encrypt(self.snap,self.cipher,self.key)
        self.key.chmod(0o600)
        with patch.dict(os.environ,{'NEXUS_ENV':'development'}):
            with self.assertRaises(ValueError):encrypt(self.snap,self.cipher,self.key)
        self.assertFalse(self.cipher.exists())

if __name__=='__main__':unittest.main()
