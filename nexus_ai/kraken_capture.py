"""One-shot Kraken spot OHLC acquisition with raw receipts; no identity proof.

Only an explicitly mapped pair key and closed, contiguous recent hourly bars
are accepted. This is not an unlimited backfill and is not broker execution.
"""
import argparse
import hashlib
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from .history_store import HistoryStore, HistoryError, _iso, _utc
from .market_data import Bar
from .provider_http import ProviderResponse, ProviderHTTPError, fetch_kraken, MAX_BYTES
from .real_data import KRAKEN_PAIRS

SOURCE = 'KRAKEN_PUBLIC'
ENDPOINT = 'https://api.kraken.com/0/public/OHLC'
SCHEMA = '''
CREATE TABLE IF NOT EXISTS kraken_capture_receipts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, instrument_id TEXT NOT NULL, pair TEXT NOT NULL,
 requested_ts TEXT NOT NULL, received_ts TEXT NOT NULL, request_description TEXT NOT NULL,
 http_status INTEGER NOT NULL, content_type TEXT NOT NULL, body_sha256 TEXT NOT NULL,
 body BLOB NOT NULL, outcome TEXT NOT NULL, bars_count INTEGER NOT NULL,
 normalization_version TEXT NOT NULL, evidence TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kraken_capture_links (
 receipt_id INTEGER NOT NULL, observation_id TEXT NOT NULL,
 PRIMARY KEY(receipt_id, observation_id)
);
CREATE TRIGGER IF NOT EXISTS kraken_receipts_no_update BEFORE UPDATE ON kraken_capture_receipts
BEGIN SELECT RAISE(ABORT, 'receipts are append-only'); END;
CREATE TRIGGER IF NOT EXISTS kraken_receipts_no_delete BEFORE DELETE ON kraken_capture_receipts
BEGIN SELECT RAISE(ABORT, 'receipts are append-only'); END;
CREATE TRIGGER IF NOT EXISTS kraken_links_no_update BEFORE UPDATE ON kraken_capture_links
BEGIN SELECT RAISE(ABORT, 'receipt links are append-only'); END;
CREATE TRIGGER IF NOT EXISTS kraken_links_no_delete BEFORE DELETE ON kraken_capture_links
BEGIN SELECT RAISE(ABORT, 'receipt links are append-only'); END;
'''


def capture(history: HistoryStore, instrument: str, *, count=2, fetcher=fetch_kraken, clock=None):
    pair = KRAKEN_PAIRS.get(instrument)
    if pair is None or isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 720:
        raise ValueError('unsupported instrument or count')
    clock = clock or (lambda: datetime.now(timezone.utc))
    with history._lock:
        history._conn.executescript(SCHEMA)
        history._conn.commit()
    requested = _utc(clock())
    url = ENDPOINT + '?' + urlencode({'pair':pair, 'interval':60})
    response = None
    try:
        response = fetcher(url)
        received = _utc(clock())
        if received < requested or not isinstance(response, ProviderResponse) or response.status != 200 or response.endpoint != ENDPOINT:
            raise HistoryError('invalid transport metadata or clock')
        raw = response.body
        if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
            raise HistoryError('invalid response size')
        payload = json.loads(raw.decode('utf-8'))
        result = payload['result']
        if payload.get('error') != [] or not isinstance(result, dict) or set(result) != {pair, 'last'}:
            raise HistoryError('unexpected pair or provider error')
        rows = result[pair]
        if not isinstance(rows, list) or len(rows) > 721:
            raise HistoryError('invalid response rows')
        parsed=[]
        for row in rows:
            if not isinstance(row, list) or len(row)<8 or type(row[0]) is not int or row[0] % 3600:
                raise HistoryError('invalid candle timestamp')
            ts=datetime.fromtimestamp(row[0],timezone.utc)
            if ts > received or (parsed and ts <= parsed[-1].ts):
                raise HistoryError('future, duplicate or unordered candle')
            parsed.append(Bar(instrument,ts,float(row[1]),float(row[2]),float(row[3]),float(row[4]),float(row[6]),len(parsed)+1,SOURCE))
        closed=[b for b in parsed if b.ts+timedelta(hours=1)<=received][-count:]
        if (len(closed)!=count or any((b.ts-a.ts)!=timedelta(hours=1) for a,b in zip(closed,closed[1:]))
            or received >= closed[-1].ts+timedelta(hours=2)):
            raise HistoryError('missing, stale or incomplete candles')
        def write_receipt(conn, ids):
            rid=conn.execute('INSERT INTO kraken_capture_receipts VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (instrument,pair,_iso(requested),_iso(received),url,response.status,response.content_type,
                 hashlib.sha256(raw).hexdigest(),raw,'ACCEPTED',len(ids),'kraken-ohlc-1h@1','UNVERIFIED_TRANSPORT_CLAIM')).lastrowid
            conn.executemany('INSERT INTO kraken_capture_links VALUES(?,?)',[(rid,oid) for oid in ids])
        saved=history.append_bars(instrument,SOURCE,3600,closed,classification='HISTORICAL',
                                  received_at=received,_after_append=write_receipt)
        return {'status':'ACCEPTED_UNVERIFIED', 'instrument_id':instrument, **saved}
    except Exception as exc:
        now=_utc(clock())
        error=('HTTP_'+str(exc.status)) if isinstance(exc,ProviderHTTPError) else type(exc).__name__
        with history._lock, history._conn:
            history._conn.execute('INSERT INTO acquisition_attempts(attempted_ts,instrument_id,source,interval_seconds,status,detail) VALUES(?,?,?,?,?,?)',
                                  (_iso(now),instrument,SOURCE,3600,'FAILED',error))
            if (isinstance(response,ProviderResponse) and response.status==200 and response.endpoint==ENDPOINT
                and isinstance(response.body,bytes) and len(response.body)<=MAX_BYTES):
                history._conn.execute('INSERT INTO kraken_capture_receipts VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (instrument,pair,_iso(requested),_iso(now),url,response.status,response.content_type,
                     hashlib.sha256(response.body).hexdigest(),response.body,'REJECTED',0,'kraken-ohlc-1h@1','UNVERIFIED_TRANSPORT_CLAIM'))
        return {'status':'FAILED','instrument_id':instrument,'reason':error}


def main():
    parser=argparse.ArgumentParser(description='Capture Kraken spot OHLC with unverified raw receipt')
    parser.add_argument('--db',required=True); parser.add_argument('--instrument',choices=sorted(KRAKEN_PAIRS),required=True)
    parser.add_argument('--count',type=int,default=2)
    args=parser.parse_args()
    if args.db == ':memory:': parser.error('persistent database required')
    h=HistoryStore(args.db)
    try:
        result=capture(h,args.instrument,count=args.count)
        print(json.dumps(result))
        return 0 if result['status']=='ACCEPTED_UNVERIFIED' else 1
    finally:h.close()

if __name__=='__main__': raise SystemExit(main())
