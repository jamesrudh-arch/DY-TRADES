"""Emit local archive evidence, never an assertion of provider or off-host origin.

Run on a quiesced immutable snapshot for comparable results. This read-only
report is useful for independent review, not a signed or tamper-proof audit.
"""
import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.verify_archive import verify


def report(path, provider, instrument):
    path = Path(path)
    if not path.is_absolute() or not path.is_file():
        raise ValueError('existing absolute archive path required')
    source = {'binance':'BINANCE_PUBLIC','kraken':'KRAKEN_PUBLIC'}[provider]
    # Hash only a quiesced single-file snapshot; active WAL databases require
    # an online backup first. The operator must prevent concurrent changes.
    digest = None
    if not Path(str(path)+'-wal').exists():
        h = hashlib.sha256()
        with path.open('rb') as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b''):
                h.update(chunk)
        digest = h.hexdigest()
    v = verify(path)
    conn = sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    conn.row_factory = sqlite3.Row
    try:
        tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        attempts=conn.execute('SELECT COUNT(*) FROM acquisition_attempts WHERE source=? AND instrument_id=?',(source,instrument)).fetchone()[0]
        bars=conn.execute('SELECT COUNT(*),MIN(open_ts),MAX(open_ts) FROM historical_bars WHERE source=? AND instrument_id=? AND interval_seconds=3600', (source,instrument)).fetchone()
        conflicts=conn.execute('SELECT COUNT(*) FROM historical_conflicts WHERE source=? AND instrument_id=?',(source,instrument)).fetchone()[0]
        predictions = resolutions = None
        if {'archived_predictions','archived_prediction_resolutions'} <= tables:
            predictions=conn.execute('SELECT COUNT(*) FROM archived_predictions p JOIN historical_bars b ON b.observation_id=p.entry_observation_id WHERE b.instrument_id=? AND b.source=?', (instrument,source)).fetchone()[0]
            resolutions=conn.execute('SELECT COUNT(*) FROM archived_prediction_resolutions r JOIN archived_predictions p ON p.prediction_id=r.prediction_id JOIN historical_bars b ON b.observation_id=p.entry_observation_id WHERE b.instrument_id=? AND b.source=?', (instrument,source)).fetchone()[0]
        receipt_count = accepted = linked = distinct = 0
        details=[]; jobs=[]
        if provider=='binance' and {'backfill_receipts','backfill_jobs','backfill_receipt_observations'} <= tables:
            receipt_count,accepted=conn.execute("SELECT COUNT(*),COALESCE(SUM(r.outcome='ACCEPTED'),0) FROM backfill_receipts r JOIN backfill_jobs j ON j.job_id=r.job_id WHERE j.instrument_id=? AND j.source=?",(instrument,source)).fetchone()
            linked,distinct=conn.execute("SELECT COUNT(*),COUNT(DISTINCT l.observation_id) FROM backfill_receipt_observations l JOIN backfill_receipts r ON r.id=l.receipt_id JOIN backfill_jobs j ON j.job_id=r.job_id WHERE j.instrument_id=? AND j.source=? AND r.outcome='ACCEPTED'",(instrument,source)).fetchone()
            if 'backfill_transport_receipts' in tables:
                details=[dict(r) for r in conn.execute("SELECT r.id,r.requested_ts,r.received_ts,r.start_ts,r.end_ts,r.body_sha256,r.outcome,t.http_status,t.endpoint,t.content_type,t.normalization_version,t.evidence FROM backfill_receipts r JOIN backfill_jobs j ON j.job_id=r.job_id LEFT JOIN backfill_transport_receipts t ON t.receipt_id=r.id WHERE j.instrument_id=? AND j.source=? ORDER BY r.id DESC LIMIT 100",(instrument,source))]
            jobs=[dict(r) for r in conn.execute('SELECT job_id,start_ts,end_ts,next_ts,status,last_error FROM backfill_jobs WHERE instrument_id=? AND source=? ORDER BY updated_ts DESC LIMIT 100',(instrument,source))]
        elif provider=='kraken' and {'kraken_capture_receipts','kraken_capture_links'} <= tables:
            receipt_count,accepted=conn.execute("SELECT COUNT(*),COALESCE(SUM(outcome='ACCEPTED'),0) FROM kraken_capture_receipts WHERE instrument_id=?",(instrument,)).fetchone()
            linked,distinct=conn.execute("SELECT COUNT(*),COUNT(DISTINCT l.observation_id) FROM kraken_capture_links l JOIN kraken_capture_receipts r ON r.id=l.receipt_id WHERE r.instrument_id=? AND r.outcome='ACCEPTED'",(instrument,)).fetchone()
            details=[dict(r) for r in conn.execute('SELECT id,pair,requested_ts,received_ts,body_sha256,outcome,bars_count,http_status,content_type,normalization_version,evidence FROM kraken_capture_receipts WHERE instrument_id=? ORDER BY id DESC LIMIT 100',(instrument,))]
        return {'schema':'dy-archive-evidence@1', 'generated_at_utc':datetime.now(timezone.utc).isoformat(),
            'provider':provider, 'source':source, 'instrument':instrument, 'interval_seconds':3600,
            'scope':'UNVERIFIED_LOCAL_ARCHIVE_ONLY', 'acceptance':'NOT_ACCEPTED',
            'single_file_sha256_if_no_wal':digest,
            'entry_linked_predictions_unverified':predictions,
            'entry_linked_resolutions_unverified':resolutions,
            'recorded_attempts_unverified':attempts, 'raw_receipts_unverified':receipt_count,
            'accepted_receipts_unverified':accepted, 'accepted_links_unverified':linked,
            'distinct_linked_observations_unverified':distinct,
            'persisted_bars_unverified':bars[0], 'first_open':bars[1], 'last_open':bars[2],
            'conflicts':conflicts, 'receipts_latest_100':details, 'jobs_latest_100':jobs,
            'sqlite_and_receipt_verification':v,
            'stages':{'provider_identity':'UNVERIFIED','genuine_https_response':'UNVERIFIED',
                'verified_historical_coverage':'UNVERIFIED','real_data_research_resolution':'NOT_ENABLED',
                'independent_off_host_recovery':'UNVERIFIED'},
            'note':'Local counts include injected fixtures. DB owners can alter database and triggers; no provider origin, identity, independent host, or performance is proved.'}
    finally:
        conn.close()


def main():
    parser=argparse.ArgumentParser(description='Read-only, explicitly unverified archive evidence JSON')
    parser.add_argument('--db',required=True); parser.add_argument('--provider',required=True,choices=['binance','kraken'])
    parser.add_argument('--instrument',required=True,choices=['BTCUSDT.SPOT','ETHUSDT.SPOT'])
    args=parser.parse_args()
    try:
        data=report(args.db,args.provider,args.instrument)
        print(json.dumps(data,indent=2,sort_keys=True))
        # Zero is only a local consistency/linked-data check, never acceptance.
        return 0 if not data['sqlite_and_receipt_verification']['errors'] and data['distinct_linked_observations_unverified'] else 1
    except (OSError,ValueError,sqlite3.Error,KeyError):
        print(json.dumps({'schema':'dy-archive-evidence@1','acceptance':'NOT_ACCEPTED','error':'archive unavailable or unreadable'}))
        return 2

if __name__=='__main__': sys.exit(main())
