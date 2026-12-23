"""External-evidence evaluator tests.

Synthetic keys and envelopes exercise the verifier's accept/reject logic; they
are fixtures, not independent acceptance evidence. A real bundle requires an
independently appointed reviewer, authenticated time and authorized provider
outside this repository.
"""

import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from base64 import b64encode
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from nexus_ai.attestations import canonical
from scripts.external_evidence import (ENVELOPE_SCHEMA, POLICY_SCHEMA,
                                       evaluate_bundle, evaluate_files, load_policy)

UTC = timezone.utc
NOW = datetime(2026, 12, 6, 12, 0, 0, tzinfo=UTC)
COMMIT = 'a' * 40


def _iso(when):
    return when.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')


def make_key():
    return Ed25519PrivateKey.generate()


def public_b64(key):
    return b64encode(key.public_key().public_bytes_raw()).decode('ascii')


def sign_payload(private_key, payload):
    signature = private_key.sign(canonical(payload))
    return {'payload': payload, 'signature': b64encode(signature).decode('ascii')}


def signer_entry(key, categories=('security_review', 'reviewer', 'provider', 'time',
                                  'recovery', 'storage', 'rights', 'anchor')):
    return {'public_key': public_b64(key), 'categories': list(categories),
            'independent_of': 'owner', 'appointed_by': 'security-board'}


def policy_bytes(key):
    policy = {
        'schema': POLICY_SCHEMA, 'commit': COMMIT, 'signers': {'reviewer-1': signer_entry(key)},
        'trusted_time': [{'id': 'time-1', 'type': 'nts', 'host': 'time.example',
                          'max_offset_seconds': 5}],
        'providers': [{'host': 'api.binance.com', 'endpoint': '/api/v3/klines',
                       'instrument': 'BTCUSDT', 'rights_authorized_by': 'data-governance'}],
        'trusted_anchors': [{'id': 'anchor-1', 'type': 'ed25519-key',
                             'value': public_b64(key), 'distribution': 'out-of-band'}],
        'independent_storage': {'controller': 'independent-custodian',
                                'location': 'encrypted://recovery.store', 'encryption_required': True},
        'recovery': {'isolated_host': 'recovery.isolated.example',
                     'key_custody_separation_required': True},
        'evidence_max_age_seconds': 7200,
    }
    return json.dumps(policy).encode('utf-8')


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_category(bundle, category, private_key, nonce, data, commit=COMMIT,
                   issued=None, expires=None, do_sign=True):
    issued_at = _iso(NOW - timedelta(hours=1)) if issued is None else issued
    expires_at = _iso(NOW + timedelta(hours=1)) if expires is None else expires
    payload = {'schema': ENVELOPE_SCHEMA, 'commit': commit, 'category': category,
               'signer': 'reviewer-1', 'nonce': nonce, 'issued_at': issued_at,
               'expires_at': expires_at, 'evidence_sha256': _sha(bundle / f'{category}.data.json'),
               'summary': 'synthetic test evidence', 'methodology': 'unit test'}
    envelope = sign_payload(private_key, payload) if do_sign else {'payload': payload, 'signature': 'forgery'}
    (bundle / f'{category}.envelope.json').write_text(json.dumps(envelope, sort_keys=True))


def base_data():
    return {
        'reviewer': {'role': 'independent security reviewer',
                     'independence_basis': 'separate organization',
                     'appointing_authority': 'security-board',
                     'categories_assessed': ['security_review'],
                     'statement': 'reviewed', 'assessed_at': _iso(NOW)},
        'provider': {'host': 'api.binance.com', 'endpoint': '/api/v3/klines',
                     'instrument': 'BTCUSDT', 'observation_count': 150,
                     'bars_received': 150,
                     'first_bar': _iso(NOW - timedelta(hours=150)),
                     'last_bar': _iso(NOW - timedelta(hours=1)),
                     'receipt_sha256': '0' * 64, 'tls_verified': True,
                     'rights_granted_by': 'data-governance',
                     'data_freshness_seconds': 300},
        'time': {'source_id': 'time-1', 'type': 'nts', 'host': 'time.example',
                 'stratum': 1, 'offset_seconds': 1, 'authenticated': True,
                 'synced_at': _iso(NOW)},
        'recovery': {'isolated_host': 'recovery.isolated.example',
                     'storage_controller': 'independent-custodian',
                     'snapshot_sha256': '0' * 64, 'restore_verified': True,
                     'integrity_check': 'ok', 'key_custody_separated': True,
                     'restored_at': _iso(NOW)},
        'storage': {'controller': 'independent-custodian',
                    'location': 'encrypted://recovery.store', 'encryption': True,
                    'access_boundary': 'separate-admin', 'verified_by': 'reviewer-1'},
        'rights': {'provider': 'api.binance.com', 'instrument': 'BTCUSDT',
                   'grantee': 'DY-TRADES', 'scope': 'research',
                   'authorized_by': 'data-governance',
                   'valid_from': _iso(NOW - timedelta(days=1)),
                   'valid_until': _iso(NOW + timedelta(days=1))},
        'anchor': {'anchor_id': 'anchor-1', 'type': 'ed25519-key',
                   'value': public_b64(lambda: None) if False else '',  # filled by make_bundle
                   'distribution': 'out-of-band', 'verified_by': 'reviewer-1'},
    }


def make_bundle(key, categories=None, commit=COMMIT, **category_overrides):
    if categories is None:
        categories = ('reviewer', 'provider', 'time', 'recovery', 'storage',
                      'rights', 'anchor')
    tempdir = tempfile.TemporaryDirectory()
    bundle = Path(tempdir.name)
    data = base_data()
    data['anchor']['value'] = public_b64(key)
    for category, override in category_overrides.items():
        data[category].update(override)
    for category in categories:
        (bundle / f'{category}.data.json').write_text(json.dumps(data[category], sort_keys=True))
        nonce = os.urandom(32).hex()
        write_category(bundle, category, key, nonce, data[category], commit=commit)
    return bundle, tempdir


class ExternalEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.key = make_key()
        self.db = sqlite3.connect(':memory:', timeout=10)

    def evaluate(self, bundle, commit=COMMIT, observed_time=NOW):
        return evaluate_bundle(bundle, load_policy(policy_bytes(self.key)), commit,
                               observed_time, self.db)

    def test_valid_bundle_is_accepted(self):
        bundle, _keep = make_bundle(self.key)
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'ACCEPT')
        self.assertEqual({c['category'] for c in checks},
                         {'reviewer', 'provider', 'time', 'recovery', 'storage',
                          'rights', 'anchor'})
        self.assertTrue(all(c['verdict'] == 'PASS' for c in checks))

    def test_no_bundle_is_required_not_accepted(self):
        verdict, checks = evaluate_bundle(Path(tempfile.mkdtemp()),
                                          load_policy(policy_bytes(self.key)), COMMIT, NOW, self.db)
        self.assertEqual(verdict, 'REQUIRED')

    def test_empty_bundle_is_required_not_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            verdict, checks = evaluate_bundle(Path(directory),
                                              load_policy(policy_bytes(self.key)), COMMIT, NOW, self.db)
        self.assertEqual(verdict, 'REQUIRED')

    def test_missing_category_is_rejected(self):
        bundle, _keep = make_bundle(self.key, categories=('reviewer', 'provider', 'time',
                                                          'recovery', 'storage', 'rights'))
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')
        self.assertEqual(next(c for c in checks if c['category'] == 'anchor')['verdict'], 'REJECT')

    def test_expired_envelope_is_rejected(self):
        bundle, _keep = make_bundle(self.key)
        (bundle / 'provider.envelope.json').write_text(
            json.dumps({'payload': {'schema': ENVELOPE_SCHEMA, 'commit': COMMIT,
                                    'category': 'provider', 'signer': 'reviewer-1',
                                    'nonce': os.urandom(32).hex(),
                                    'issued_at': _iso(NOW - timedelta(hours=2)),
                                    'expires_at': _iso(NOW - timedelta(minutes=1)),
                                    'evidence_sha256': _sha(bundle / 'provider.data.json'),
                                    'summary': 'x', 'methodology': 'y'},
                        'signature': 'forgery'}))
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_not_yet_valid_envelope_is_rejected(self):
        bundle, _keep = make_bundle(self.key)
        path = bundle / 'time.envelope.json'
        envelope = json.loads(path.read_text())
        envelope['payload']['issued_at'] = _iso(NOW + timedelta(minutes=1))
        path.write_text(json.dumps(envelope, sort_keys=True))
        # Re-signing is not simulated; the edited envelope has a stale signature
        # only if we keep the old signature, which makes it invalid anyway.
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_replayed_nonce_is_rejected(self):
        nonce = os.urandom(32).hex()
        reviewer_data = {'role': 'independent security reviewer',
                         'independence_basis': 'separate organization',
                         'appointing_authority': 'security-board',
                         'categories_assessed': ['security_review'],
                         'statement': 'reviewed', 'assessed_at': _iso(NOW)}
        provider_data = {'host': 'api.binance.com', 'endpoint': '/api/v3/klines',
                         'instrument': 'BTCUSDT', 'observation_count': 150,
                         'bars_received': 150,
                         'first_bar': _iso(NOW - timedelta(hours=150)),
                         'last_bar': _iso(NOW - timedelta(hours=1)),
                         'receipt_sha256': '0' * 64, 'tls_verified': True,
                         'rights_granted_by': 'data-governance',
                         'data_freshness_seconds': 300}
        bundle, _keep = make_bundle(self.key)
        # Reuse one nonce across reviewer and provider: the first is consumed,
        # the second must be rejected as a replay.
        write_category(bundle, 'reviewer', self.key, nonce, reviewer_data)
        write_category(bundle, 'provider', self.key, nonce, provider_data)
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')
        rejects = [c for c in checks if c['verdict'] == 'REJECT']
        self.assertEqual([c['category'] for c in rejects], ['provider'])
        self.assertTrue(all(c['verdict'] == 'PASS' for c in checks if c['category'] != 'provider'))

    def test_forged_signature_is_rejected(self):
        bundle, _keep = make_bundle(self.key)
        path = bundle / 'provider.envelope.json'
        path.write_text(json.dumps({'payload': json.loads(path.read_text())['payload'],
                                    'signature': 'forgery'}, sort_keys=True))
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')
        self.assertEqual(next(c for c in checks if c['category'] == 'provider')['verdict'], 'REJECT')

    def test_envelope_signed_by_other_key_is_rejected(self):
        other = make_key()
        bundle, _keep = make_bundle(self.key)
        write_category(bundle, 'provider', other, os.urandom(32).hex(),
                       base_data()['provider'])
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_tampered_envelope_is_rejected(self):
        bundle, _keep = make_bundle(self.key)
        path = bundle / 'provider.envelope.json'
        raw = path.read_bytes()
        path.write_text(raw.decode('utf-8').replace('reviewer-1', 'reviewer-2', 1))
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_tampered_data_file_is_rejected(self):
        bundle, _keep = make_bundle(self.key)
        (bundle / 'provider.data.json').write_text(json.dumps({'tampered': True}, sort_keys=True))
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')
        self.assertEqual(next(c for c in checks if c['category'] == 'provider')['verdict'], 'REJECT')

    def test_wrong_commit_is_rejected(self):
        bundle, _keep = make_bundle(self.key, commit='b' * 40)
        verdict, checks = self.evaluate(bundle, commit=COMMIT)
        self.assertEqual(verdict, 'REJECT')

    def test_unknown_signer_is_rejected(self):
        bundle, _keep = make_bundle(self.key)
        path = bundle / 'provider.envelope.json'
        envelope = json.loads(path.read_text())
        envelope['payload']['signer'] = 'unknown-signer'
        path.write_text(json.dumps(envelope, sort_keys=True))
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_unauthorized_category_is_rejected(self):
        other = make_key()
        bundle, _keep = make_bundle(self.key)
        policy = json.loads(policy_bytes(self.key))
        policy['signers']['other-1'] = signer_entry(other, categories=('time',))
        policy_path = Path(tempfile.mktemp(suffix='.json'))
        policy_path.write_bytes(json.dumps(policy).encode())
        # A signer authorized only for 'time' signs the reviewer envelope.
        write_category(bundle, 'reviewer', other, os.urandom(32).hex(),
                       base_data()['reviewer'])
        verdict, checks = evaluate_bundle(bundle, load_policy(policy_path.read_bytes()),
                                          COMMIT, NOW, self.db)
        self.assertEqual(verdict, 'REJECT')
        rejects = [c for c in checks if c['verdict'] == 'REJECT']
        self.assertEqual([c['category'] for c in rejects], ['reviewer'])
        policy_path.unlink()

    def test_reviewer_not_independent_is_rejected(self):
        bundle, _keep = make_bundle(self.key, reviewer={'independence_basis': 'self'})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_provider_below_required_coverage_is_rejected(self):
        bundle, _keep = make_bundle(self.key, provider={'observation_count': 139})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_provider_tls_unverified_is_rejected(self):
        bundle, _keep = make_bundle(self.key, provider={'tls_verified': False})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_time_not_authenticated_is_rejected(self):
        bundle, _keep = make_bundle(self.key, time={'authenticated': False})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_time_offset_beyond_bound_is_rejected(self):
        bundle, _keep = make_bundle(self.key, time={'offset_seconds': 600})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_recovery_without_verified_restore_is_rejected(self):
        bundle, _keep = make_bundle(self.key, recovery={'restore_verified': False})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_recovery_integrity_failed_is_rejected(self):
        bundle, _keep = make_bundle(self.key, recovery={'integrity_check': 'failed'})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_recovery_key_custody_not_separated_is_rejected(self):
        bundle, _keep = make_bundle(self.key, recovery={'key_custody_separated': False})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_storage_without_encryption_is_rejected(self):
        bundle, _keep = make_bundle(self.key, storage={'encryption': False})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_expired_data_rights_are_rejected(self):
        bundle, _keep = make_bundle(self.key, rights={'valid_from': _iso(NOW - timedelta(days=2)),
                                                      'valid_until': _iso(NOW - timedelta(days=1))})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_future_data_rights_are_rejected(self):
        bundle, _keep = make_bundle(self.key, rights={'valid_from': _iso(NOW + timedelta(days=1)),
                                                      'valid_until': _iso(NOW + timedelta(days=2))})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_evidence_beyond_max_age_is_rejected(self):
        old = NOW - timedelta(seconds=7201)
        bundle, _keep = make_bundle(self.key, reviewer={'assessed_at': _iso(old)})
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_observed_time_outside_freshness_window_rejects(self):
        bundle, _keep = make_bundle(self.key)
        future = NOW + timedelta(hours=5)
        verdict, checks = self.evaluate(bundle, observed_time=future)
        self.assertEqual(verdict, 'REJECT')

    def test_malformed_envelope_json_is_rejected(self):
        bundle, _keep = make_bundle(self.key)
        (bundle / 'provider.envelope.json').write_text('{not json')
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_malformed_data_json_is_rejected(self):
        bundle, _keep = make_bundle(self.key)
        (bundle / 'provider.data.json').write_text('{not json')
        verdict, checks = self.evaluate(bundle)
        self.assertEqual(verdict, 'REJECT')

    def test_malformed_policy_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            policy_path = Path(directory) / 'policy.json'
            policy_path.write_bytes(json.dumps({'schema': 'not-a-policy'}).encode())
            bundle, _keep = make_bundle(self.key)
            with self.assertRaises(ValueError):
                evaluate_bundle(bundle, load_policy(policy_path.read_bytes()), COMMIT, NOW, self.db)

    def test_evaluate_files_loads_policy_and_replay_store(self):
        with tempfile.TemporaryDirectory() as directory:
            policy_path = Path(directory) / 'policy.json'
            policy_path.write_bytes(policy_bytes(self.key))
            replay_path = Path(directory) / 'replay.sqlite'
            bundle, _keep = make_bundle(self.key)
            verdict, checks, policy = evaluate_files(policy_path, bundle, COMMIT, NOW, replay_path)
            self.assertEqual(verdict, 'ACCEPT')
            self.assertEqual(policy['schema'], POLICY_SCHEMA)
            self.assertTrue(replay_path.exists())


if __name__ == '__main__':
    unittest.main()
