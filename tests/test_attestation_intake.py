"""Synthetic signing keys exercise intake, not an independent review or trusted clock."""
import base64
import hashlib
import json
import sqlite3
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from nexus_ai.attestations import AttestationError, canonical, verify_envelope
from scripts.phase4b_acceptance import inspect_attestation

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
COMMIT = 'a' * 40
NONCE = 'b' * 64
DATA = b'synthetic review artifact'
DIGEST = hashlib.sha256(DATA).hexdigest()


class AttestationTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        public = self.key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        self.policy = {'reviewer': {'public_key': base64.b64encode(public).decode(), 'categories': ['security_review']}}
        self.payload = {'schema':'dy-attestation@1', 'commit':COMMIT, 'category':'security_review',
                        'signer':'reviewer', 'nonce':NONCE, 'issued_at':'2025-12-31T23:59:00Z',
                        'expires_at':'2026-01-01T00:59:00Z', 'evidence_sha256':DIGEST,
                        'summary':'Synthetic fixture', 'methodology':'Local unit test'}
        self.db = sqlite3.connect(':memory:')

    def tearDown(self):
        self.db.close()

    def envelope(self, payload=None, key=None):
        payload = payload or self.payload
        return json.dumps({'payload':payload, 'signature':base64.b64encode((key or self.key).sign(canonical(payload))).decode()}).encode()

    def verify(self, raw=None, **changes):
        args = dict(policy=self.policy, expected_commit=COMMIT, expected_nonce=NONCE,
                    evidence_sha256=DIGEST, observed_time=NOW, replay_db=self.db)
        args.update(changes)
        return verify_envelope(raw or self.envelope(), **args)

    def test_signature_and_artifact_binding_then_replay_rejected(self):
        result = self.verify()
        self.assertEqual(result['status'], 'SIGNATURE_VERIFIED_ONLY')
        with self.assertRaisesRegex(AttestationError, 'replayed'): self.verify()

    def test_forgery_and_mismatches_do_not_consume_challenge(self):
        for raw, changes in ((self.envelope(key=Ed25519PrivateKey.generate()), {}),
                             (self.envelope(), {'expected_commit':'c'*40}),
                             (self.envelope(), {'expected_nonce':'d'*64}),
                             (self.envelope(), {'evidence_sha256':'e'*64}),
                             (self.envelope(), {'policy':{}}),
                             (self.envelope(), {'policy':{'reviewer':{**self.policy['reviewer'],'categories':['provider']}}})):
            with self.subTest(changes=changes):
                with self.assertRaises(AttestationError): self.verify(raw, **changes)
        self.assertEqual(self.verify()['status'], 'SIGNATURE_VERIFIED_ONLY')

    def test_expiry_future_excessive_lifetime_and_timezone(self):
        for now in (NOW - timedelta(minutes=2), NOW + timedelta(hours=1), datetime(2026,1,1)):
            with self.subTest(now=now):
                with self.assertRaises(AttestationError): self.verify(observed_time=now)
        altered = {**self.payload, 'expires_at':'2026-01-03T00:00:00Z'}
        with self.assertRaises(AttestationError): self.verify(self.envelope(altered))

    def test_malformed_duplicate_and_extra_fields(self):
        for raw in (b'{"payload":{},"payload":{},"signature":""}', b'{}', b'X'*65537,
                    self.envelope({**self.payload, 'extra':'x'}),
                    self.envelope({**self.payload, 'issued_at':'not-a-time'})):
            with self.subTest(raw=raw[:40]):
                with self.assertRaises(AttestationError): self.verify(raw)

    def test_intake_integrates_pinned_policy_evidence_and_persistent_replay(self):
        # Evaluator intentionally uses an untrusted local wall clock for this
        # provisional check; synthetic evidence never closes any gate.
        now = datetime.now(timezone.utc).replace(microsecond=0)
        self.payload['issued_at'] = (now-timedelta(minutes=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
        self.payload['expires_at'] = (now+timedelta(minutes=5)).strftime('%Y-%m-%dT%H:%M:%SZ')
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name, content in [('envelope',self.envelope()),('policy',json.dumps(self.policy).encode()),('evidence',DATA)]:
                p=root/name; p.write_bytes(content); p.chmod(0o600)
            args=SimpleNamespace(attestation=str(root/'envelope'), attestation_policy=str(root/'policy'),
                                 attestation_evidence=str(root/'evidence'), attestation_nonce=NONCE,
                                 attestation_replay_db=str(root/'replay.sqlite'))
            result=inspect_attestation(args,COMMIT)
            self.assertEqual(result['status'],'SIGNATURE_VERIFIED_ONLY')
            self.assertIn('LOCAL_UNTRUSTED',result['clock'])
            with self.assertRaisesRegex(AttestationError,'replayed'): inspect_attestation(args,COMMIT)
            (root/'policy').chmod(0o644)
            with self.assertRaises(ValueError): inspect_attestation(args,COMMIT)

    def test_malformed_replay_store_or_trigger_fails_closed(self):
        self.db.close()
        cases = ("CREATE TABLE attestation_nonces (nonce TEXT)",
                 "CREATE TABLE attestation_nonces (nonce TEXT PRIMARY KEY NOT NULL ON CONFLICT IGNORE)")
        for statement in cases:
            with self.subTest(statement=statement):
                self.db=sqlite3.connect(':memory:')
                try:
                    self.db.execute(statement)
                    with self.assertRaisesRegex(AttestationError,'invalid replay store schema'): self.verify()
                finally:self.db.close()
        self.db=sqlite3.connect(':memory:')
        self.db.execute('CREATE TABLE attestation_nonces (nonce TEXT PRIMARY KEY NOT NULL)')
        self.db.execute('CREATE TRIGGER erase_nonce AFTER INSERT ON attestation_nonces BEGIN DELETE FROM attestation_nonces; END')
        with self.assertRaisesRegex(AttestationError,'invalid replay store schema'): self.verify()

    def test_concurrent_duplicate_consumption_allows_only_one(self):
        raw=self.envelope()
        barrier=threading.Barrier(2); outcomes=[]; errors=[]
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'replay.db'
            def worker():
                try:
                    with sqlite3.connect(path,timeout=10) as db:
                        barrier.wait(timeout=5)
                        try:
                            self.verify(raw,replay_db=db)
                            outcomes.append('verified')
                        except AttestationError as exc:
                            outcomes.append(str(exc))
                except Exception as exc:errors.append(exc)
            threads=[threading.Thread(target=worker) for _ in range(2)]
            for thread in threads:thread.start()
            for thread in threads:thread.join(timeout=10)
            self.assertFalse(errors);self.assertTrue(all(not t.is_alive() for t in threads))
            self.assertCountEqual(outcomes,['verified','replayed nonce'])

    def test_replay_store_failure_is_closed(self):
        self.db.close()
        with self.assertRaisesRegex(AttestationError, 'replay store unavailable'): self.verify()
        self.db=sqlite3.connect(':memory:')
        self.db.execute('CREATE TABLE unrelated (id INTEGER)')
        self.db.execute('INSERT INTO unrelated VALUES (1)')
        with self.assertRaisesRegex(AttestationError,'pending transaction'): self.verify()
        self.db.rollback()
        self.assertEqual(self.verify()['status'], 'SIGNATURE_VERIFIED_ONLY')


if __name__ == '__main__': unittest.main()
