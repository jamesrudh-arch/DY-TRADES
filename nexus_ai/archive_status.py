"""Read-only status of a configured acquisition archive, not worker liveness."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional


def archive_status(path: Optional[str]) -> dict:
    if not path or path == ':memory:':
        return {'status': 'NOT_CONFIGURED', 'worker_liveness': 'UNKNOWN',
                'note': 'Set NEXUS_HISTORY_DB to a persistent worker archive.'}
    db = Path(path)
    if not db.is_file():
        return {'status': 'ARCHIVE_NOT_FOUND', 'worker_liveness': 'UNKNOWN',
                'note': 'The configured archive does not exist; it was not created by this request.'}
    try:
        conn = sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)
        try:
            groups = conn.execute('''SELECT instrument_id,source,classification,interval_seconds,
                 COUNT(*),MIN(open_ts),MAX(open_ts),MAX(received_ts) FROM historical_bars
                 GROUP BY instrument_id,source,classification,interval_seconds
                 ORDER BY instrument_id,source LIMIT 200''').fetchall()
            attempts = conn.execute('''SELECT attempted_ts,instrument_id,source,status FROM acquisition_attempts
                 ORDER BY id DESC LIMIT 20''').fetchall()
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            pred = conn.execute('SELECT COUNT(*) FROM archived_predictions').fetchone()[0] if 'archived_predictions' in tables else 0
            res = conn.execute('SELECT COUNT(*) FROM archived_prediction_resolutions').fetchone()[0] if 'archived_prediction_resolutions' in tables else 0
        finally:
            conn.close()
    except (OSError, sqlite3.Error):
        return {'status':'ARCHIVE_UNREADABLE', 'worker_liveness':'UNKNOWN',
                'note':'Could not read the archive schema or database.'}
    keys = ('instrument_id','source','classification','interval_seconds','count','first_open_ts','last_open_ts','latest_received_ts')
    return {'status':'ARCHIVE_READABLE', 'worker_liveness':'UNKNOWN',
            'datasets':[dict(zip(keys, r)) for r in groups],
            'recent_attempts':[dict(zip(('attempted_ts','instrument_id','source','status'), r)) for r in attempts],
            'archive_predictions':pred, 'archive_resolutions':res,
            'note':'Recorded attempts are not proof of worker liveness or provider connectivity. Coverage is not guaranteed contiguous.'}
