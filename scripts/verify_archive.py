"""Read-only SQLite and backfill-receipt checks, not provider authentication."""
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nexus_ai.history_store import _validate
from nexus_ai.market_data import Bar
from nexus_ai.real_data import KRAKEN_PAIRS


def verify(path):
    db = Path(path)
    if not db.is_file():
        raise ValueError('existing archive file required')
    conn = sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)
    errors = []
    try:
        integrity = [row[0] for row in conn.execute('PRAGMA integrity_check')]
        if integrity != ['ok']:
            errors.append('SQLite integrity check failed')
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        count = linked = 0
        if {'backfill_jobs','backfill_receipts','backfill_receipt_observations'} <= tables:
            for rid, instrument, start, end, received, digest, raw, outcome in conn.execute('''SELECT r.id,j.instrument_id,r.start_ts,r.end_ts,r.received_ts,r.body_sha256,r.body,r.outcome
                FROM backfill_receipts r JOIN backfill_jobs j ON r.job_id=j.job_id ORDER BY r.id'''):
                count += 1
                if hashlib.sha256(raw).hexdigest() != digest:
                    errors.append('receipt %s body hash mismatch' % rid)
                ids = [r[0] for r in conn.execute('SELECT observation_id FROM backfill_receipt_observations WHERE receipt_id=?', (rid,))]
                linked += len(ids)
                if outcome == 'REJECTED':
                    if ids: errors.append('rejected receipt %s has links' % rid)
                    continue
                if outcome != 'ACCEPTED':
                    errors.append('receipt %s has unknown outcome' % rid); continue
                try:
                    rows=json.loads(raw.decode('utf-8'))
                    expected_count=int((datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()/3600)
                    if not isinstance(rows,list) or len(rows)!=expected_count: raise ValueError('count')
                    computed=[]
                    for i,r in enumerate(rows):
                        start_ms=int(datetime.fromisoformat(start).timestamp()*1000)+i*3600000
                        if r[0] != start_ms or r[6] != start_ms+3599999: raise ValueError('timestamp')
                        bar=Bar(instrument,datetime.fromtimestamp(r[0]/1000,timezone.utc),float(r[1]),float(r[2]),float(r[3]),float(r[4]),float(r[5]),i+1,'BINANCE_PUBLIC')
                        computed.append(_validate(bar,instrument,'BINANCE_PUBLIC',3600,datetime.fromisoformat(received),'HISTORICAL')[0])
                    if len(ids)!=len(computed) or set(ids)!=set(computed): raise ValueError('link mismatch')
                    for oid in ids:
                        stored=conn.execute('SELECT instrument_id,source,classification,interval_seconds,open_ts,received_ts,open,high,low,close,volume FROM historical_bars WHERE observation_id=?',(oid,)).fetchone()
                        if not stored: raise ValueError('missing bar')
                        bar=Bar(stored[0],datetime.fromisoformat(stored[4]),*stored[6:11],source=stored[1])
                        if _validate(bar,stored[0],stored[1],stored[3],datetime.fromisoformat(stored[5]),stored[2])[0] != oid:
                            raise ValueError('archive content mismatch')
                except (ValueError, TypeError, IndexError, KeyError, UnicodeError):
                    errors.append('receipt %s raw-to-archive verification failed' % rid)
            orphans=conn.execute('SELECT COUNT(*) FROM backfill_receipts r LEFT JOIN backfill_jobs j ON r.job_id=j.job_id WHERE j.job_id IS NULL').fetchone()[0]
            orphan_links=conn.execute('SELECT COUNT(*) FROM backfill_receipt_observations l LEFT JOIN backfill_receipts r ON l.receipt_id=r.id WHERE r.id IS NULL').fetchone()[0]
            if orphans or orphan_links: errors.append('orphan receipts or links')
            if 'backfill_transport_receipts' in tables:
                bad = conn.execute("""SELECT COUNT(*) FROM backfill_transport_receipts t
                    LEFT JOIN backfill_receipts r ON r.id=t.receipt_id WHERE r.id IS NULL
                    OR t.http_status<>200 OR t.endpoint<>'https://api.binance.com/api/v3/klines'
                    OR t.normalization_version<>'binance-klines-1h@1' OR t.evidence<>'UNVERIFIED_TRANSPORT_CLAIM'""").fetchone()[0]
                if bad: errors.append('invalid or orphan transport metadata')
            receipt_status = 'CHECKED'
        else:
            receipt_status = 'NO_BACKFILL_SCHEMA'
        kraken_count = kraken_links = 0
        if {'kraken_capture_receipts', 'kraken_capture_links'} <= tables:
            for rid,instrument,pair,received,digest,raw,outcome,n,status,version,evidence in conn.execute('''SELECT id,instrument_id,pair,received_ts,body_sha256,body,outcome,bars_count,http_status,normalization_version,evidence FROM kraken_capture_receipts ORDER BY id'''):
                kraken_count += 1
                ids=[r[0] for r in conn.execute('SELECT observation_id FROM kraken_capture_links WHERE receipt_id=?',(rid,))]
                kraken_links+=len(ids)
                if hashlib.sha256(raw).hexdigest()!=digest or status!=200 or version!='kraken-ohlc-1h@1' or evidence!='UNVERIFIED_TRANSPORT_CLAIM':
                    errors.append('kraken receipt %s metadata mismatch' % rid)
                if outcome == 'REJECTED':
                    if ids: errors.append('rejected kraken receipt %s has links' % rid)
                    continue
                try:
                    if outcome != 'ACCEPTED' or n < 1: raise ValueError('outcome')
                    payload=json.loads(raw.decode('utf-8')); result=payload['result']
                    if KRAKEN_PAIRS.get(instrument)!=pair or payload.get('error') != [] or set(result) != {pair,'last'}: raise ValueError('pair')
                    now=datetime.fromisoformat(received)
                    rows=[r for r in result[pair] if datetime.fromtimestamp(r[0],timezone.utc).timestamp()+3600<=now.timestamp()][-n:]
                    if len(rows)!=n: raise ValueError('count')
                    computed=[]; previous=None
                    for r in rows:
                        if type(r[0]) is not int or r[0]%3600 or (previous is not None and r[0]-previous!=3600): raise ValueError('timestamp')
                        previous=r[0]
                        bar=Bar(instrument,datetime.fromtimestamp(r[0],timezone.utc),float(r[1]),float(r[2]),float(r[3]),float(r[4]),float(r[6]),source='KRAKEN_PUBLIC')
                        computed.append(_validate(bar,instrument,'KRAKEN_PUBLIC',3600,now,'HISTORICAL')[0])
                    if len(ids)!=len(computed) or set(ids)!=set(computed): raise ValueError('links')
                    for oid in ids:
                        stored=conn.execute('SELECT instrument_id,source,classification,interval_seconds,open_ts,received_ts,open,high,low,close,volume FROM historical_bars WHERE observation_id=?',(oid,)).fetchone()
                        if not stored: raise ValueError('missing bar')
                        bar=Bar(stored[0],datetime.fromisoformat(stored[4]),*stored[6:11],source=stored[1])
                        if _validate(bar,stored[0],stored[1],stored[3],datetime.fromisoformat(stored[5]),stored[2])[0]!=oid: raise ValueError('content')
                except (ValueError,TypeError,IndexError,KeyError,UnicodeError,OverflowError,AttributeError,OSError):
                    errors.append('kraken receipt %s raw-to-archive verification failed' % rid)
            orphans=conn.execute('SELECT COUNT(*) FROM kraken_capture_links l LEFT JOIN kraken_capture_receipts r ON r.id=l.receipt_id WHERE r.id IS NULL').fetchone()[0]
            if orphans: errors.append('orphan kraken links')
        return {'integrity_check':integrity, 'receipt_status':receipt_status,
                'receipts_checked':count, 'observation_links_checked':linked,
                'kraken_receipts_checked':kraken_count, 'kraken_observation_links_checked':kraken_links,
                'errors':errors, 'note':'Local consistency only; not provider origin, rights, completeness, or tamper-proof evidence.'}
    finally:
        conn.close()


def main():
    if len(sys.argv)!=2:
        print('usage: python3 scripts/verify_archive.py ARCHIVE_DB', file=sys.stderr); return 2
    try:
        report=verify(sys.argv[1]); print(json.dumps(report,indent=2))
        return 1 if report['errors'] else 0
    except (ValueError, sqlite3.Error, OSError) as exc:
        print(type(exc).__name__ + ': archive unavailable or unreadable',file=sys.stderr); return 1

if __name__=='__main__': sys.exit(main())
