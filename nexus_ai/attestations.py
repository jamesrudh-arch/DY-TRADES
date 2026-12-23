"""Verify signed evidence envelopes; this alone never certifies Phase 4B.

The trust policy and challenge must be delivered to the verifier over a
separately trusted channel, never inside an evidence envelope. A caller must
also establish trusted UTC and validate the underlying evidence and the
independence/authority of each signer before accepting any gate. The code
below is a cryptographic intake primitive, not that acceptance decision.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

_HEX40 = re.compile(r'[0-9a-f]{40}\Z')
_HEX64 = re.compile(r'[0-9a-f]{64}\Z')
_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:@/-]{0,127}\Z')
_CATEGORIES = frozenset({'security_review', 'reviewer', 'provider', 'time', 'recovery',
                         'storage', 'rights', 'anchor', 'cross_system'})
_PAYLOAD_FIELDS = frozenset({'schema', 'commit', 'category', 'signer', 'nonce', 'issued_at',
                             'expires_at', 'evidence_sha256', 'summary', 'methodology'})


class AttestationError(ValueError):
    pass


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AttestationError('duplicate JSON key')
        result[key] = value
    return result


def parse_json(raw):
    if not isinstance(raw, bytes) or len(raw) > 65536:
        raise AttestationError('invalid evidence size')
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(AttestationError('invalid JSON number')))
    except (ValueError, UnicodeDecodeError, RecursionError) as exc:
        raise AttestationError('invalid JSON') from exc


def _decode(value, size):
    if not isinstance(value, str):
        raise AttestationError('invalid base64')
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise AttestationError('invalid base64') from exc
    if len(decoded) != size or base64.b64encode(decoded).decode('ascii') != value:
        raise AttestationError('invalid base64 length or encoding')
    return decoded


def _time(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', value):
        raise AttestationError('invalid UTC timestamp')
    try:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise AttestationError('invalid UTC timestamp') from exc


def canonical(payload):
    return json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def verify_envelope(raw, *, policy, expected_commit, expected_nonce, evidence_sha256, observed_time, replay_db, expected_schema='dy-attestation@1'):
    """Verify signature, pinned signer role, bounds and one-time challenge.

    `observed_time` must be obtained from a separately authenticated and
    sufficiently accurate clock. This function cannot establish that property.
    `replay_db` is a caller-owned persistent SQLite connection on controlled
    storage. Losing or rolling back it defeats the replay record; never use an
    untrusted database as a security boundary. `policy` is operator-pinned,
    mapping signer IDs to {'public_key': base64 raw Ed25519 key, 'categories':
    [...]}. A signature proves a key signed a statement, not its truth.
    """
    if not isinstance(expected_commit, str) or not _HEX40.fullmatch(expected_commit):
        raise AttestationError('invalid expected commit')
    if expected_nonce is not None and (
            not isinstance(expected_nonce, str) or not _HEX64.fullmatch(expected_nonce)):
        raise AttestationError('invalid expected nonce')
    if not isinstance(observed_time, datetime) or observed_time.tzinfo is None or observed_time.utcoffset() != timedelta(0):
        raise AttestationError('UTC observation required')
    envelope = parse_json(raw)
    if not isinstance(envelope, dict) or set(envelope) != {'payload', 'signature'}:
        raise AttestationError('invalid envelope')
    p = envelope['payload']
    if not isinstance(p, dict) or set(p) != _PAYLOAD_FIELDS or p['schema'] != expected_schema:
        raise AttestationError('invalid payload schema')
    if p['commit'] != expected_commit or (expected_nonce is not None and p['nonce'] != expected_nonce):
        raise AttestationError('commit or nonce mismatch')
    if not isinstance(p['nonce'], str) or not _HEX64.fullmatch(p['nonce']):
        raise AttestationError('invalid envelope nonce')
    if not isinstance(p['signer'], str) or not _ID.fullmatch(p['signer']):
        raise AttestationError('invalid signer')
    if not isinstance(p['category'], str) or p['category'] not in _CATEGORIES:
        raise AttestationError('invalid category')
    if (not isinstance(p['evidence_sha256'], str) or not _HEX64.fullmatch(p['evidence_sha256'])
            or not isinstance(evidence_sha256, str) or p['evidence_sha256'] != evidence_sha256):
        raise AttestationError('invalid or mismatched evidence hash')
    for field in ('summary', 'methodology'):
        if not isinstance(p[field], str) or not 1 <= len(p[field]) <= 4000 or not p[field].strip():
            raise AttestationError('invalid review text')
    issued, expires = _time(p['issued_at']), _time(p['expires_at'])
    now = observed_time.astimezone(timezone.utc)
    if not issued <= now < expires or not timedelta(0) < expires-issued <= timedelta(days=1):
        raise AttestationError('not yet valid, expired or excessive validity')
    if not isinstance(policy, dict) or p['signer'] not in policy or not isinstance(policy[p['signer']], dict):
        raise AttestationError('unknown signer')
    signer = policy[p['signer']]
    if set(signer) != {'public_key', 'categories'} or not isinstance(signer['categories'], list) or p['category'] not in signer['categories']:
        raise AttestationError('signer not authorized for category')
    key, signature = _decode(signer['public_key'], 32), _decode(envelope['signature'], 64)
    try:
        Ed25519PublicKey.from_public_bytes(key).verify(signature, canonical(p))
    except InvalidSignature as exc:
        raise AttestationError('invalid signature') from exc
    try:
        if replay_db.in_transaction:
            raise AttestationError('replay connection must not have a pending transaction')
    except sqlite3.Error as exc:
        raise AttestationError('replay store unavailable') from exc
    try:
        # Schema validation and nonce consumption must be in the same write
        # transaction. A table without a primary key or a trigger deleting
        # inserted nonces would otherwise silently defeat replay protection.
        replay_db.execute('BEGIN IMMEDIATE')
        replay_db.execute('CREATE TABLE IF NOT EXISTS main.attestation_nonces (nonce TEXT PRIMARY KEY NOT NULL)')
        schema = replay_db.execute("SELECT type, sql FROM main.sqlite_master WHERE name = 'attestation_nonces'").fetchone()
        columns = replay_db.execute('PRAGMA main.table_info(attestation_nonces)').fetchall()
        triggers = replay_db.execute("SELECT 1 FROM main.sqlite_master WHERE type = 'trigger' AND tbl_name = 'attestation_nonces' LIMIT 1").fetchone()
        if (schema != ('table', 'CREATE TABLE attestation_nonces (nonce TEXT PRIMARY KEY NOT NULL)')
                or columns != [(0, 'nonce', 'TEXT', 1, None, 1)] or triggers):
            raise AttestationError('invalid replay store schema')
        inserted = replay_db.execute('INSERT INTO main.attestation_nonces (nonce) VALUES (?)', (p['nonce'],))
        if inserted.rowcount != 1:
            raise AttestationError('nonce was not recorded')
        replay_db.commit()
    except AttestationError:
        replay_db.rollback()
        raise
    except sqlite3.IntegrityError as exc:
        replay_db.rollback()
        raise AttestationError('replayed nonce') from exc
    except sqlite3.Error as exc:
        replay_db.rollback()
        raise AttestationError('replay store unavailable') from exc
    return {'status': 'SIGNATURE_VERIFIED_ONLY', 'commit': p['commit'], 'signer': p['signer'],
            'category': p['category'], 'evidence_sha256': p['evidence_sha256'],
            'envelope_sha256': hashlib.sha256(raw).hexdigest(),
            'note': 'Not Phase 4B acceptance: clock, signer independence, underlying evidence and claims require independent verification.'}
