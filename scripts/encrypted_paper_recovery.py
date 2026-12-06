"""Local authenticated encryption for paper snapshots, not an off-host drill.

Supply a separately managed 32-byte key file and an independently protected
expected plaintext digest. This tool cannot establish operator independence,
secure transfer, destination identity, key custody or host isolation.
"""
from __future__ import annotations
import argparse
import hashlib
import hmac
import json
import os
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from nexus_ai.paper_journal import PaperJournalError
from nexus_ai.staging_security import _private_file, environment
from scripts.paper_recovery import verify
from scripts.staging_backup import _publish

MAGIC = b'DY-PAPER-AESGCM-1\x00'
MAX_BYTES = 32 * 1024 * 1024


def _read_private(path, maximum):
    _private_file(path, must_exist=True)
    with path.open('rb') as stream:
        data = stream.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError('file exceeds size limit')
    return data


def _key(path):
    key = _read_private(Path(path), 32)
    if len(key) != 32:
        raise ValueError('AES-256 key must contain exactly 32 bytes')
    return key


def _output(destination, data, prefix):
    _private_file(destination, must_exist=False)
    fd, name = tempfile.mkstemp(prefix=prefix, dir=destination.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        return tmp
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def encrypt(source, destination, key_path):
    if environment() != 'staging': raise ValueError('staging environment required')
    source, destination = Path(source), Path(destination)
    _private_file(destination, must_exist=False)
    if destination.exists() or source == destination: raise FileExistsError('destination must be new')
    key = _key(key_path)
    info = verify(source)
    data = _read_private(source, MAX_BYTES)
    if not hmac.compare_digest(hashlib.sha256(data).hexdigest(), info['sha256']):
        raise ValueError('snapshot changed during encryption')
    header = MAGIC + bytes.fromhex(info['sha256'])
    nonce = os.urandom(12)
    encrypted = header + nonce + AESGCM(key).encrypt(nonce, data, header)
    temp = _output(destination, encrypted, '.paper-encrypted-')
    try:
        _publish(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return {'status':'LOCAL_ENCRYPTED_SNAPSHOT', **info, 'ciphertext_sha256':hashlib.sha256(encrypted).hexdigest(),
            'note':'Local encryption only; no independent transfer or recovery established.'}


def _decrypt_bytes(source, key, expected_sha256):
    if not isinstance(expected_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', expected_sha256):
        raise ValueError('independently protected SHA-256 required')
    data = _read_private(source, MAX_BYTES + len(MAGIC) + 32 + 12 + 16)
    header_len = len(MAGIC) + 32
    if len(data) < header_len + 12 + 16 or not data.startswith(MAGIC):
        raise ValueError('invalid encrypted snapshot')
    header, nonce, ciphertext = data[:header_len], data[header_len:header_len+12], data[header_len+12:]
    if not hmac.compare_digest(header[len(MAGIC):].hex(), expected_sha256):
        raise ValueError('expected snapshot digest mismatch')
    try:
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, header)
    except InvalidTag as exc:
        raise ValueError('encrypted snapshot authentication failed') from exc
    if not hmac.compare_digest(hashlib.sha256(plaintext).hexdigest(), expected_sha256):
        raise ValueError('decrypted snapshot digest mismatch')
    return plaintext


def decrypt(source, destination, key_path, expected_sha256):
    if environment() != 'staging': raise ValueError('staging environment required')
    source, destination = Path(source), Path(destination)
    _private_file(destination, must_exist=False)
    if destination.exists() or source == destination: raise FileExistsError('destination must be new')
    plaintext = _decrypt_bytes(source, _key(key_path), expected_sha256)
    temp = _output(destination, plaintext, '.paper-decrypted-')
    try:
        info = verify(temp)
        if not hmac.compare_digest(info['sha256'], expected_sha256):
            raise ValueError('verified snapshot digest mismatch')
        _publish(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return {'status':'LOCAL_DECRYPTED_RESTORE_VERIFIED', **info,
            'note':'Local consistency only; independent recovery requires external verification.'}


def rotate(source, destination, old_key_path, new_key_path, expected_sha256):
    """Re-encrypt one recovery point without overwriting its old version.

    Both keys must come from independently managed private files. This does not
    erase the old ciphertext or key; retain or revoke them according to policy.
    A hard kill during journal verification can leave an owner-only plaintext
    temporary file which must be cleaned by the operator.
    """
    if environment() != 'staging': raise ValueError('staging environment required')
    source, destination = Path(source), Path(destination)
    _private_file(destination, must_exist=False)
    if destination.exists() or source == destination: raise FileExistsError('destination must be new')
    old_key, new_key = _key(old_key_path), _key(new_key_path)
    if hmac.compare_digest(old_key, new_key):
        raise ValueError('rotation requires a different key')
    plaintext = _decrypt_bytes(source, old_key, expected_sha256)
    temp = _output(destination, plaintext, '.paper-rotation-check-')
    try:
        info = verify(temp)
        if not hmac.compare_digest(info['sha256'], expected_sha256):
            raise ValueError('verified snapshot digest mismatch')
    finally:
        temp.unlink(missing_ok=True)
    header = MAGIC + bytes.fromhex(expected_sha256)
    nonce = os.urandom(12)
    encrypted = header + nonce + AESGCM(new_key).encrypt(nonce, plaintext, header)
    temp = _output(destination, encrypted, '.paper-rotated-')
    try:
        _publish(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return {'status':'LOCAL_KEY_ROTATION_VERIFIED', **info,
            'ciphertext_sha256':hashlib.sha256(encrypted).hexdigest(),
            'note':'Local rotation only; prior ciphertext and key must be managed separately.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('encrypt', 'decrypt'):
        p = sub.add_parser(action)
        p.add_argument('source'); p.add_argument('destination'); p.add_argument('--key-file', required=True)
        if action == 'decrypt': p.add_argument('--sha256', required=True)
    p = sub.add_parser('rotate')
    p.add_argument('source'); p.add_argument('destination')
    p.add_argument('--old-key-file', required=True); p.add_argument('--new-key-file', required=True)
    p.add_argument('--sha256', required=True)
    args = parser.parse_args()
    try:
        if args.action == 'encrypt':
            result = encrypt(args.source, args.destination, args.key_file)
        elif args.action == 'decrypt':
            result = decrypt(args.source, args.destination, args.key_file, args.sha256)
        else:
            result = rotate(args.source, args.destination, args.old_key_file, args.new_key_file, args.sha256)
        print(json.dumps(result, sort_keys=True)); return 0
    except (OSError, ValueError, sqlite3.Error, PaperJournalError):
        print('encrypted paper recovery failed; check private paths, key and integrity', file=sys.stderr); return 1


if __name__ == '__main__': raise SystemExit(main())
