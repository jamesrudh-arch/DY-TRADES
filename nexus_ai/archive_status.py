"""Read-only status of a configured acquisition archive, not worker liveness."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional
from datetime import datetime, timezone
from .provider_capabilities import capabilities, unsupported_archive_instruments


def archive_status(path: Optional[str]) -> dict:
    if not path or path == ':memory:':
        return {'status': 'NOT_CONFIGURED', 'worker_liveness': 'UNKNOWN', 'providers': capabilities(),
                'note': 'Set NEXUS_HISTORY_DB to a persistent worker archive.'}
    db = Path(path)
    if not db.is_file():
        return {'status': 'ARCHIVE_NOT_FOUND', 'worker_liveness': 'UNKNOWN', 'providers': capabilities(),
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
            providers = capabilities(conn)
            conflicts = conn.execute('SELECT COUNT(*) FROM historical_conflicts').fetchone()[0] if 'historical_conflicts' in tables else 0
            receipts = conn.execute('SELECT COUNT(*) FROM backfill_receipts').fetchone()[0] if 'backfill_receipts' in tables else 0
            transport_receipts = conn.execute('SELECT COUNT(*) FROM backfill_transport_receipts').fetchone()[0] if 'backfill_transport_receipts' in tables else 0
            kraken_receipts = conn.execute('SELECT COUNT(*) FROM kraken_capture_receipts').fetchone()[0] if 'kraken_capture_receipts' in tables else 0
            observations = conn.execute('SELECT COUNT(*) FROM historical_bars').fetchone()[0]
            attempt_count = conn.execute('SELECT COUNT(*) FROM acquisition_attempts').fetchone()[0]
            accepted_responses = conn.execute("SELECT COUNT(*) FROM backfill_receipts WHERE outcome='ACCEPTED'").fetchone()[0] if 'backfill_receipts' in tables else 0
            accepted_responses += conn.execute("SELECT COUNT(*) FROM kraken_capture_receipts WHERE outcome='ACCEPTED'").fetchone()[0] if 'kraken_capture_receipts' in tables else 0
            receipt_links = conn.execute('SELECT COUNT(*) FROM backfill_receipt_observations').fetchone()[0] if 'backfill_receipt_observations' in tables else 0
            receipt_links += conn.execute('SELECT COUNT(*) FROM kraken_capture_links').fetchone()[0] if 'kraken_capture_links' in tables else 0
            jobs = [dict(zip(('job_id','instrument_id','start_ts','end_ts','next_ts','status','updated_ts','last_error'), r)) for r in conn.execute(
                'SELECT job_id,instrument_id,start_ts,end_ts,next_ts,status,updated_ts,last_error FROM backfill_jobs ORDER BY updated_ts DESC LIMIT 50')] if 'backfill_jobs' in tables else []
            gap_counts = {}
            for iid, source, classification, interval, *_ in groups:
                times = conn.execute('SELECT open_ts FROM historical_bars WHERE instrument_id=? AND source=? AND classification=? AND interval_seconds=? ORDER BY open_ts LIMIT 10001',
                                     (iid, source, classification, interval))
                previous = None; missing = 0; irregular = 0; scanned = 0; capped = False
                for (value,) in times:
                    scanned += 1
                    if scanned > 10000:
                        capped = True
                        break
                    current = datetime.fromisoformat(value)
                    if previous is not None:
                        elapsed = (current-previous).total_seconds()
                        if elapsed > interval:
                            missing += max(0, int(elapsed // interval)-1)
                        if elapsed % interval:
                            irregular += 1
                    previous = current
                gap_counts[(iid, source, classification, interval)] = (missing, irregular, capped)
        finally:
            conn.close()
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return {'status':'ARCHIVE_UNREADABLE', 'worker_liveness':'UNKNOWN',
                'note':'Could not read the archive schema or database.'}
    keys = ('instrument_id','source','classification','interval_seconds','count','first_open_ts','last_open_ts','latest_received_ts')
    datasets = []
    now = datetime.now(timezone.utc)
    for row in groups:
        entry = dict(zip(keys, row))
        entry['internal_missing_intervals_estimate'], entry['irregular_intervals'], entry['gap_scan_truncated'] = gap_counts[tuple(row[:4])]
        entry['calendar_status'] = 'UNKNOWN'
        entry['evidence_category'] = 'SYNTHETIC_TEST_ONLY' if entry['classification'] == 'SYNTHETIC_REPLAY' else 'UNVERIFIED_HISTORICAL'
        entry['latest_bar_age_seconds'] = max(0, (now-datetime.fromisoformat(row[6])).total_seconds())
        datasets.append(entry)
    return {'status':'ARCHIVE_READABLE', 'worker_liveness':'UNKNOWN',
            'datasets':datasets, 'providers':providers, 'unsupported_archive_instruments':unsupported_archive_instruments(), 'recent_backfill_jobs':jobs,
            'conflicting_observations':conflicts, 'raw_response_count':receipts + kraken_receipts, 'kraken_raw_response_count':kraken_receipts,
            'transport_metadata_count':transport_receipts, 'archived_observations':observations,
            'verified_genuine_observations':0, 'last_genuine_acquisition':None,
            'acceptance_stages': {'recorded_attempts':attempt_count, 'connection':'NOT_INDEPENDENTLY_VERIFIED',
                'genuine_response':'UNVERIFIED', 'raw_responses_archived':receipts + kraken_receipts,
                'accepted_receipts_unverified':accepted_responses, 'observation_links_unverified':receipt_links,
                'persisted_reopened':'NOT_ESTABLISHED_BY_STATUS', 'verified_coverage':'UNVERIFIED',
                'verified_real_prediction_resolution':'NOT_ENABLED',
                'note':'Counts include injectable test data and duplicate links, not proof of genuine acquisition.'},
            'database_integrity':'NOT_RUN', 'last_successful_backup':'UNKNOWN', 'last_successful_restore_test':'UNKNOWN',
            'archive_file_bytes':sum(p.stat().st_size for p in (db, Path(str(db)+'-wal')) if p.exists()),
            'recent_attempts':[dict(zip(('attempted_ts','instrument_id','source','status'), r)) for r in attempts],
            'archive_predictions':pred, 'archive_resolutions':res,
            'note':'Attempts are not proof of current health or provider identity. Gaps are estimates without calendar or boundary coverage. Job list limited to 50; gap scan limited to first 10000 bars per dataset.'}
