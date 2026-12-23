"""Fail-closed external-evidence evaluation for Phase 4B acceptance.

This module verifies externally supplied, independently attested evidence
bundles against a pinned trust policy. It never self-attests: without a
verifiable bundle the verdict is REQUIRED or REJECT, never ACCEPT. Local
automation, wall clocks, fixtures and self-issued signatures cannot satisfy
the policy.

Formal schemas (all versions @1):

  dy.external-evidence-policy@1  trust policy, delivered over a trusted channel
  dy.external-evidence-envelope@1  signed envelope (reuses nexus_ai.attestations
                                   payload fields, bound to one evidence file)
  per-category evidence data: reviewer, provider, time, recovery, storage,
                              rights, anchor

A bundle is a directory containing, for each required category C:
  C.envelope.json   signed envelope whose evidence_sha256 hashes C.data.json
  C.data.json       structured category evidence

Verdicts: REQUIRED (no bundle), REJECT (any check fails), ACCEPT (every
required category passes its cryptographic and semantic checks).

The caller supplies the authenticated observation time and the replay store;
this module never reads a local clock and never issues nonces.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nexus_ai.attestations import (  # noqa: E402
    AttestationError, _HEX40, _HEX64, _ID, canonical, parse_json, verify_envelope,
)

POLICY_SCHEMA = 'dy.external-evidence-policy@1'
ENVELOPE_SCHEMA = 'dy.external-evidence-envelope@1'

REQUIRED_CATEGORIES = (
    'reviewer', 'provider', 'time', 'recovery', 'storage', 'rights', 'anchor',
)

_CATEGORY_DATA_SCHEMAS = {
    'reviewer': {
        'fields': ('role', 'independence_basis', 'appointing_authority',
                   'categories_assessed', 'statement', 'assessed_at'),
        'independence_required': True,
    },
    'provider': {
        'fields': ('host', 'endpoint', 'instrument', 'observation_count',
                   'bars_received', 'first_bar', 'last_bar', 'receipt_sha256',
                   'tls_verified', 'rights_granted_by', 'data_freshness_seconds'),
        'tls_required': True,
        'freshness_field': 'data_freshness_seconds',
    },
    'time': {
        'fields': ('source_id', 'type', 'host', 'stratum', 'offset_seconds',
                   'authenticated', 'synced_at'),
        'auth_required': True,
    },
    'recovery': {
        'fields': ('isolated_host', 'storage_controller', 'snapshot_sha256',
                   'restore_verified', 'integrity_check', 'key_custody_separated',
                   'restored_at'),
        'restore_required': True,
        'custody_required': True,
    },
    'storage': {
        'fields': ('controller', 'location', 'encryption', 'access_boundary',
                   'verified_by'),
        'encryption_required': True,
    },
    'rights': {
        'fields': ('provider', 'instrument', 'grantee', 'scope', 'authorized_by',
                   'valid_from', 'valid_until'),
        'validity_fields': ('valid_from', 'valid_until'),
    },
    'anchor': {
        'fields': ('anchor_id', 'type', 'value', 'distribution', 'verified_by'),
    },
}

_TIME_RE = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ')


class ExternalEvidenceError(ValueError):
    """Fail-closed verification failure."""


def _utc(value):
    if not isinstance(value, str) or not _TIME_RE.fullmatch(value):
        raise ExternalEvidenceError('invalid UTC timestamp')
    try:
        return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise ExternalEvidenceError('invalid UTC timestamp') from exc


def _require_fields(data, fields, category):
    if not isinstance(data, dict):
        raise ExternalEvidenceError(f'{category} evidence is not an object')
    missing = [f for f in fields if f not in data]
    if missing:
        raise ExternalEvidenceError(f'{category} evidence missing fields: {", ".join(missing)}')
    for field in fields:
        value = data[field]
        if isinstance(value, str) and not value.strip():
            raise ExternalEvidenceError(f'{category} field {field!r} is empty')
    return data


def _sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def load_policy(raw):
    """Validate and return a trust policy. Never accepts a self-appointed owner
    as the independent reviewer or the independent storage controller."""
    policy = parse_json(raw)
    if not isinstance(policy, dict) or set(policy) != {
        'schema', 'commit', 'signers', 'trusted_time', 'providers',
        'trusted_anchors', 'independent_storage', 'recovery',
        'evidence_max_age_seconds',
    } or policy['schema'] != POLICY_SCHEMA:
        raise ExternalEvidenceError('invalid policy schema')
    if not isinstance(policy['commit'], str) or not _HEX40.fullmatch(policy['commit']):
        raise ExternalEvidenceError('invalid policy commit')
    signers = policy['signers']
    if not isinstance(signers, dict) or not signers:
        raise ExternalEvidenceError('policy needs at least one signer')
    for signer_id, signer in signers.items():
        if not _ID.fullmatch(signer_id):
            raise ExternalEvidenceError('invalid signer id')
        if not isinstance(signer, dict) or set(signer) != {
            'public_key', 'categories', 'independent_of', 'appointed_by',
        }:
            raise ExternalEvidenceError('invalid signer entry')
        try:
            base64.b64decode(signer['public_key'], validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ExternalEvidenceError('invalid signer key') from exc
        if not isinstance(signer['categories'], list) or not signer['categories']:
            raise ExternalEvidenceError('signer needs categories')
        if not isinstance(signer['independent_of'], str) or not signer['independent_of'].strip():
            raise ExternalEvidenceError('independence basis required')
        if not isinstance(signer['appointed_by'], str) or not signer['appointed_by'].strip():
            raise ExternalEvidenceError('appointing authority required')
    for entry in policy['trusted_time']:
        if not isinstance(entry, dict) or set(entry) != {
            'id', 'type', 'host', 'max_offset_seconds',
        } or entry['type'] not in ('nts', 'rfc3161', 'authenticated-https'):
            raise ExternalEvidenceError('invalid trusted time source')
        if not isinstance(entry['max_offset_seconds'], (int, float)) \
                or entry['max_offset_seconds'] <= 0:
            raise ExternalEvidenceError('invalid time offset bound')
    for entry in policy['providers']:
        if not isinstance(entry, dict) or set(entry) != {
            'host', 'endpoint', 'instrument', 'rights_authorized_by',
        } or not all(isinstance(entry[k], str) and entry[k].strip() for k in entry):
            raise ExternalEvidenceError('invalid provider entry')
    for entry in policy['trusted_anchors']:
        if not isinstance(entry, dict) or set(entry) != {
            'id', 'type', 'value', 'distribution',
        } or entry['type'] not in ('ed25519-key', 'tsa-certificate'):
            raise ExternalEvidenceError('invalid trust anchor')
    storage = policy['independent_storage']
    if not isinstance(storage, dict) or set(storage) != {
        'controller', 'location', 'encryption_required',
    } or not isinstance(storage['encryption_required'], bool):
        raise ExternalEvidenceError('invalid independent storage policy')
    recovery = policy['recovery']
    if not isinstance(recovery, dict) or set(recovery) != {
        'isolated_host', 'key_custody_separation_required',
    } or not isinstance(recovery['key_custody_separation_required'], bool):
        raise ExternalEvidenceError('invalid recovery policy')
    if not isinstance(policy['evidence_max_age_seconds'], (int, float)) \
            or policy['evidence_max_age_seconds'] <= 0:
        raise ExternalEvidenceError('invalid evidence max age')
    return policy


def _verify_envelope(raw, policy, category, expected_commit, replay_db, observed_time, data_sha):
    """Cryptographic intake: signature, signer authority, commit binding,
    freshness window, replay protection and evidence binding. A verified
    signature attests a signer's statement, not its truth."""
    envelope = parse_json(raw)
    if not isinstance(envelope, dict) or set(envelope) != {'payload', 'signature'}:
        raise ExternalEvidenceError(f'{category} envelope is not signed')
    p = envelope['payload']
    expected_payload = {'schema', 'commit', 'category', 'signer', 'nonce',
                        'issued_at', 'expires_at', 'evidence_sha256', 'summary', 'methodology'}
    if not isinstance(p, dict) or set(p) != expected_payload or p['schema'] != ENVELOPE_SCHEMA:
        raise ExternalEvidenceError(f'{category} invalid envelope payload schema')
    if p['category'] != category:
        raise ExternalEvidenceError(f'{category} envelope category mismatch')
    signer_view = {
        signer_id: {'public_key': entry['public_key'], 'categories': entry['categories']}
        for signer_id, entry in policy.items()
    }
    try:
        return verify_envelope(
            raw, policy=signer_view, expected_commit=expected_commit,
            expected_nonce=None, evidence_sha256=data_sha,
            observed_time=observed_time, replay_db=replay_db,
            expected_schema=ENVELOPE_SCHEMA,
        )
    except AttestationError as exc:
        raise ExternalEvidenceError(f'{category} attestation failed: {exc}') from exc


def evaluate_bundle(bundle_dir, policy, commit, observed_time, replay_db):
    """Fail-closed evaluation of one evidence bundle.

    Returns (verdict, checks) where verdict is 'ACCEPT', 'REJECT' or
    'REQUIRED'. `observed_time` must be authenticated UTC supplied by the
    caller; `replay_db` is a persistent SQLite connection on controlled
    storage used for one-time nonce consumption.
    """
    bundle_dir = Path(bundle_dir)
    checks = []
    if not bundle_dir.is_dir():
        return 'REQUIRED', [{'category': None, 'verdict': 'REQUIRED',
                             'reason': 'no external evidence bundle supplied'}]
    if not isinstance(observed_time, datetime) or observed_time.utcoffset() != timedelta(0):
        raise ExternalEvidenceError('authenticated UTC observation required')

    present = sorted(cat for cat in REQUIRED_CATEGORIES
                     if (bundle_dir / f'{cat}.envelope.json').is_file()
                     and (bundle_dir / f'{cat}.data.json').is_file())
    if not present:
        return 'REQUIRED', [{'category': None, 'verdict': 'REQUIRED',
                             'reason': 'bundle present but no verifiable evidence categories'}]

    max_age = timedelta(seconds=policy['evidence_max_age_seconds'])
    now = observed_time.astimezone(timezone.utc)

    for category in REQUIRED_CATEGORIES:
        envelope_path = bundle_dir / f'{category}.envelope.json'
        data_path = bundle_dir / f'{category}.data.json'
        if not envelope_path.is_file() or not data_path.is_file():
            checks.append({'category': category, 'verdict': 'REJECT',
                           'reason': f'missing {category} envelope or data evidence'})
            continue
        try:
            raw = envelope_path.read_bytes()
            data_sha = _sha(data_path)
            attestation = _verify_envelope(raw, policy['signers'], category, commit,
                                           replay_db, observed_time, data_sha)
            data = parse_json(data_path.read_bytes())
            spec = _CATEGORY_DATA_SCHEMAS[category]
            _require_fields(data, spec['fields'], category)
            _semantic(category, data, policy, now, max_age, attestation)
            checks.append({'category': category, 'verdict': 'PASS',
                           'reason': f'{category} evidence verified',
                           'signer': attestation['signer']})
        except (ExternalEvidenceError, AttestationError, OSError, ValueError) as exc:
            checks.append({'category': category, 'verdict': 'REJECT',
                           'reason': f'{category} evidence rejected: {exc}'})

    rejected = [c for c in checks if c['verdict'] != 'PASS']
    verdict = 'REJECT' if rejected else 'ACCEPT'
    return verdict, checks


def _semantic(category, data, policy, now, max_age, attestation):
    signer_id = attestation['signer']
    signer = policy['signers'][signer_id]
    spec = _CATEGORY_DATA_SCHEMAS[category]

    if spec.get('independence_required'):
        if data['independence_basis'] == 'self':
            raise ExternalEvidenceError('reviewer is not independent of the owner')
        if data.get('appointing_authority') != signer['appointed_by']:
            raise ExternalEvidenceError('reviewer appointment does not match signer')
        if 'security_review' not in data.get('categories_assessed', []):
            raise ExternalEvidenceError('reviewer not authorized for security_review')
        issued = _utc(data['assessed_at'])
        if now - issued > max_age:
            raise ExternalEvidenceError('reviewer attestation is stale')

    if category == 'provider':
        entry = next((e for e in policy['providers']
                      if e['host'] == data['host'] and e['instrument'] == data['instrument']),
                     None)
        if entry is None:
            raise ExternalEvidenceError('provider host/instrument not in trust policy')
        if entry['rights_authorized_by'] != data.get('rights_granted_by'):
            raise ExternalEvidenceError('provider rights authorization mismatch')
        if not data.get('tls_verified'):
            raise ExternalEvidenceError('provider TLS was not verified')
        if data.get('observation_count', 0) < 140:
            raise ExternalEvidenceError('provider observations below required coverage')
        freshness = data.get(spec.get('freshness_field'))
        if not isinstance(freshness, (int, float)) or freshness <= 0 \
                or freshness > policy['evidence_max_age_seconds']:
            raise ExternalEvidenceError('provider observations are not fresh')

    if category == 'time':
        source = next((e for e in policy['trusted_time'] if e['id'] == data['source_id']),
                      None)
        if source is None:
            raise ExternalEvidenceError('time source not in trust policy')
        if not data.get('authenticated'):
            raise ExternalEvidenceError('time source is not authenticated')
        offset = abs(data.get('offset_seconds', 0))
        if not isinstance(offset, (int, float)) or offset > source['max_offset_seconds']:
            raise ExternalEvidenceError('time offset exceeds authenticated bound')

    if category == 'recovery':
        if data.get('isolated_host') != policy['recovery']['isolated_host']:
            raise ExternalEvidenceError('recovery host is not the isolated host')
        if not data.get('restore_verified'):
            raise ExternalEvidenceError('isolated restore was not verified')
        if data.get('integrity_check') != 'ok':
            raise ExternalEvidenceError('recovery integrity check failed')
        if spec.get('custody_required') and not data.get('key_custody_separated'):
            raise ExternalEvidenceError('recovery key custody is not separated')

    if category == 'storage':
        if data.get('controller') != policy['independent_storage']['controller']:
            raise ExternalEvidenceError('storage controller is not independent')
        if spec.get('encryption_required') and not data.get('encryption'):
            raise ExternalEvidenceError('independent storage is not encrypted')

    if category == 'rights':
        entry = next((e for e in policy['providers']
                      if e['host'] == data['provider'] and e['instrument'] == data['instrument']),
                     None)
        if entry is None or entry['rights_authorized_by'] != data.get('authorized_by'):
            raise ExternalEvidenceError('data rights are not authorized by policy')
        valid_from = _utc(data['valid_from'])
        valid_until = _utc(data['valid_until'])
        if not valid_from <= now < valid_until:
            raise ExternalEvidenceError('data rights are not currently valid')

    if category == 'anchor':
        anchor = next((e for e in policy['trusted_anchors'] if e['id'] == data['anchor_id']),
                      None)
        if anchor is None or anchor['type'] != data.get('type') \
                or anchor['value'] != data.get('value'):
            raise ExternalEvidenceError('trust anchor not authenticated')
        if data.get('distribution') != anchor['distribution']:
            raise ExternalEvidenceError('trust anchor distribution mismatch')


def evaluate_files(policy_path, bundle_dir, commit, observed_time, replay_db_path):
    """Convenience: load policy from file, open/create the replay store,
    evaluate one bundle, return (verdict, checks, policy)."""
    policy = load_policy(Path(policy_path).read_bytes())
    if Path(replay_db_path).exists() and not Path(replay_db_path).is_file():
        raise ExternalEvidenceError('replay store path is not a regular file')
    db = sqlite3.connect(replay_db_path, timeout=10)
    try:
        verdict, checks = evaluate_bundle(bundle_dir, policy, commit, observed_time, db)
        return verdict, checks, policy
    finally:
        db.close()
