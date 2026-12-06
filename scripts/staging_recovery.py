"""Transfer/restore a verified snapshot to a private directory, atomically.

This copies only SQLite archive snapshots. Encryption, destination trust and
independent off-host transport are operator responsibilities.
"""
import argparse
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nexus_ai.staging_security import _private_file, environment
from scripts.staging_backup import _publish
from scripts.verify_archive import verify


def transfer(source, destination):
    if environment() != 'staging':
        raise ValueError('staging environment required')
    src, dst = Path(source), Path(destination)
    _private_file(src, must_exist=True)
    _private_file(dst, must_exist=False)
    if src == dst: raise ValueError('distinct destination required')
    conn = sqlite3.connect(src.as_uri() + '?mode=ro', uri=True)
    try:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='historical_bars'").fetchone():
            raise ValueError('not an archive')
    finally:
        conn.close()
    before = verify(src)
    if before['errors'] or before['integrity_check'] != ['ok']:
        raise ValueError('source failed verification')
    fd, name = tempfile.mkstemp(prefix='.nexus-recovery-', dir=dst.parent)
    temp = Path(name)
    try:
        digest = hashlib.sha256()
        with os.fdopen(fd, 'wb') as out, src.open('rb') as source_file:
            while True:
                chunk = source_file.read(1024*1024)
                if not chunk: break
                out.write(chunk)
                digest.update(chunk)
            out.flush(); os.fsync(out.fileno())
        copied = hashlib.sha256()
        with temp.open('rb') as f:
            for chunk in iter(lambda: f.read(1024*1024), b''):
                copied.update(chunk)
        if digest.digest() != copied.digest(): raise ValueError('transfer hash mismatch')
        after = verify(temp)
        if after['errors'] or after['integrity_check'] != ['ok']:
            raise ValueError('destination verification failed')
        _publish(temp, dst)
        return {'status':'LOCAL_TRANSFER_VERIFIED', 'sha256':digest.hexdigest(),
                'verification':after, 'note':'No encryption or independent off-host recovery implied.'}
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description='Copy a snapshot into a private recovery directory without overwriting')
    parser.add_argument('source'); parser.add_argument('destination')
    args = parser.parse_args()
    try:
        print(json.dumps(transfer(args.source, args.destination)))
        return 0
    except (ValueError, OSError, sqlite3.Error):
        print('transfer failed: verify permissions, destination and archive', file=sys.stderr)
        return 1

if __name__=='__main__': sys.exit(main())
