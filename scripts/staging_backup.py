"""Owner-only, no-overwrite SQLite archive snapshot with local reopen check.

This does not encrypt, transfer off-host, authenticate an operator, or test a
host disaster recovery. Use a separately authenticated OS account and volume.
"""
import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nexus_ai.staging_security import _private_file, environment
from scripts.verify_archive import verify


def backup(source, destination):
    if environment() != 'staging':
        raise ValueError('staging environment required')
    src, dst = Path(source), Path(destination)
    _private_file(src, must_exist=True)
    _private_file(dst, must_exist=False)
    if src == dst:
        raise ValueError('backup destination must be distinct')
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(dst, flags, 0o600)
    os.close(fd)
    try:
        input_db = sqlite3.connect(src.as_uri() + '?mode=ro', uri=True)
        output_db = sqlite3.connect(dst)
        try:
            if not input_db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='historical_bars'").fetchone():
                raise ValueError('source is not an archive')
            input_db.backup(output_db)
            if output_db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('snapshot integrity failed')
        finally:
            output_db.close()
            input_db.close()
        check = verify(dst)
        if check['errors']:
            raise ValueError('snapshot consistency failed')
        with open(dst, 'rb') as f:
            os.fsync(f.fileno())
        return {'status':'LOCAL_SNAPSHOT_REOPENED', 'verification':check,
                'note':'No encryption, off-host copy, or independent recovery implied.'}
    except Exception:
        dst.unlink(missing_ok=True)
        raise


def main():
    parser=argparse.ArgumentParser(description='Private no-overwrite staging archive snapshot')
    parser.add_argument('source'); parser.add_argument('destination')
    args=parser.parse_args()
    try:
        print(json.dumps(backup(args.source,args.destination)))
        return 0
    except (ValueError, OSError, sqlite3.Error):
        print('snapshot failed: verify configuration, permissions, destination and integrity', file=sys.stderr)
        return 1

if __name__=='__main__': sys.exit(main())
