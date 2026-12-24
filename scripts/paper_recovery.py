"""Private paper-ledger snapshot and hash-checked restore; no off-host claim.

The caller must secure the artifact, trusted expected digest and transfer.
This script does not encrypt, attest origin, or capture the separate archive.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nexus_ai.paper_journal import DurablePaperEngine, PaperJournalError
from nexus_ai.staging_security import _private_file, environment
from nexus_ai.store import Store
from scripts.staging_backup import _publish


def _digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def verify(path):
    """Verify the outbox file and the durable paper journal on a private copy.

    Under the full-move architecture the outbox file is the ONLY SQLite role.
    The durable journal (paper_events, hash-chained) is restored from the
    outbox working set. No replay to Supabase is attempted on this path:
    verification is read-only and must never mutate the recovery point.
    """
    path = Path(path)
    _private_file(path, must_exist=True)
    if Path(str(path)+'-wal').exists():
        raise ValueError('quiesced single-file snapshot required')
    initial = _digest(path)
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as conn:
        if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('SQLite integrity failure')
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'outbox' not in tables:
            raise ValueError('missing outbox table (journal file)')
        rows = conn.execute("SELECT COUNT(*) FROM outbox WHERE kind='paper_event'").fetchone()
        if rows is None or rows[0] == 0:
            raise ValueError('empty paper journal')
    store = Store(path, allow_replay=False)
    try:
        paper = DurablePaperEngine(store)
        result = {'sha256': initial, 'sequence': paper.sequence,
                  'last_event_hash': paper.last_hash, 'accounts': len(paper.accounts),
                  'orders': len(paper.orders), 'kill_switch_active': paper.kill_switch_active}
    finally:
        store.close()
    if initial != _digest(path):
        raise ValueError('verification modified the recovery point')
    return result


def snapshot(source, destination):
    if environment() != 'staging': raise ValueError('staging environment required')
    src, dst = Path(source), Path(destination)
    _private_file(src, must_exist=True); _private_file(dst, must_exist=False)
    if dst.exists() or src == dst: raise FileExistsError('destination must be new')
    fd, name = tempfile.mkstemp(prefix='.paper-snapshot-', dir=dst.parent)
    os.close(fd); temp = Path(name)
    try:
        source_db = sqlite3.connect(src.as_uri()+'?mode=ro', uri=True)
        target_db = sqlite3.connect(temp)
        try:
            source_db.backup(target_db)
        finally:
            target_db.close(); source_db.close()
        result = verify(temp)
        with temp.open('rb') as f: os.fsync(f.fileno())
        _publish(temp, dst)
        return {'status': 'LOCAL_SNAPSHOT_VERIFIED', **result,
                'note': 'No independent recovery, encryption or external origin is established.'}
    finally:
        temp.unlink(missing_ok=True)


def restore(source, destination, expected_sha256):
    if environment() != 'staging': raise ValueError('staging environment required')
    src, dst = Path(source), Path(destination)
    _private_file(src, must_exist=True); _private_file(dst, must_exist=False)
    if dst.exists() or src == dst: raise FileExistsError('destination must be new')
    if not isinstance(expected_sha256, str) or not re.fullmatch('[0-9a-f]{64}', expected_sha256):
        raise ValueError('expected SHA-256 required from separately protected source')
    if Path(str(src)+'-wal').exists(): raise ValueError('quiesced snapshot required')
    fd, name = tempfile.mkstemp(prefix='.paper-restore-', dir=dst.parent); temp = Path(name)
    try:
        with os.fdopen(fd, 'wb') as out, src.open('rb') as inp:
            shutil.copyfileobj(inp, out, 1024*1024); out.flush(); os.fsync(out.fileno())
        if _digest(temp) != expected_sha256: raise ValueError('recovery artifact digest mismatch')
        result = verify(temp)
        if result['sha256'] != expected_sha256: raise ValueError('verified snapshot digest mismatch')
        _publish(temp, dst)
        return {'status':'LOCAL_RESTORE_VERIFIED', **result,
                'note':'Local consistency only; independent host and origin require separate evidence.'}
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='action', required=True)
    create=subs.add_parser('snapshot'); create.add_argument('source'); create.add_argument('destination')
    recover=subs.add_parser('restore'); recover.add_argument('source'); recover.add_argument('destination'); recover.add_argument('--sha256',required=True)
    args=parser.parse_args()
    try:
        result = snapshot(args.source,args.destination) if args.action == 'snapshot' else restore(args.source,args.destination,args.sha256)
        print(json.dumps(result,sort_keys=True)); return 0
    except (OSError, ValueError, sqlite3.Error, PaperJournalError):
        print('paper recovery failed: check path, integrity, expected hash and journal',file=sys.stderr); return 1

if __name__=='__main__': raise SystemExit(main())
