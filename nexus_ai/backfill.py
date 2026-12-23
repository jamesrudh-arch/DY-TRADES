"""Resumable Binance spot hourly backfill. No source authenticity is implied.

Only closed UTC-hour ranges for explicitly mapped spot pairs are accepted.
Raw response bodies, observation links and cursor advance commit together.
Tests use injected transports; callers must separately verify provider origin,
calendar, access, retention rights, clock, and endpoint semantics.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from .acquisition import SUPPORTED_INSTRUMENTS
from .history_store import HistoryError, HistoryStore, _iso, _utc
from .market_data import Bar
from .provider_http import ProviderResponse, ProviderHTTPError, fetch_binance

SOURCE = 'BINANCE_PUBLIC'
ENDPOINT = 'https://api.binance.com/api/v3/klines'
INTERVAL = 3600
MAX_RESPONSE = 8 * 1024 * 1024
SCHEMA = '''
CREATE TABLE IF NOT EXISTS backfill_jobs (
 job_id TEXT PRIMARY KEY, instrument_id TEXT NOT NULL, source TEXT NOT NULL,
 start_ts TEXT NOT NULL, end_ts TEXT NOT NULL, next_ts TEXT NOT NULL,
 status TEXT NOT NULL, updated_ts TEXT NOT NULL, last_error TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS backfill_receipts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL,
 requested_ts TEXT NOT NULL, received_ts TEXT NOT NULL, start_ts TEXT NOT NULL,
 end_ts TEXT NOT NULL, request_description TEXT NOT NULL,
 body_sha256 TEXT NOT NULL, body BLOB NOT NULL, outcome TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS backfill_receipt_observations (
 receipt_id INTEGER NOT NULL, observation_id TEXT NOT NULL,
 PRIMARY KEY(receipt_id, observation_id)
);
CREATE TABLE IF NOT EXISTS backfill_transport_receipts (
 receipt_id INTEGER PRIMARY KEY, http_status INTEGER NOT NULL, endpoint TEXT NOT NULL,
 content_type TEXT NOT NULL, normalization_version TEXT NOT NULL, evidence TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS backfill_transport_no_update BEFORE UPDATE ON backfill_transport_receipts
BEGIN SELECT RAISE(ABORT, 'transport receipts are append-only'); END;
CREATE TRIGGER IF NOT EXISTS backfill_transport_no_delete BEFORE DELETE ON backfill_transport_receipts
BEGIN SELECT RAISE(ABORT, 'transport receipts are append-only'); END;
CREATE TRIGGER IF NOT EXISTS backfill_receipts_no_update BEFORE UPDATE ON backfill_receipts
BEGIN SELECT RAISE(ABORT, 'receipts are append-only'); END;
CREATE TRIGGER IF NOT EXISTS backfill_receipts_no_delete BEFORE DELETE ON backfill_receipts
BEGIN SELECT RAISE(ABORT, 'receipts are append-only'); END;
CREATE TRIGGER IF NOT EXISTS backfill_links_no_update BEFORE UPDATE ON backfill_receipt_observations
BEGIN SELECT RAISE(ABORT, 'receipt links are append-only'); END;
CREATE TRIGGER IF NOT EXISTS backfill_links_no_delete BEFORE DELETE ON backfill_receipt_observations
BEGIN SELECT RAISE(ABORT, 'receipt links are append-only'); END;
'''


def _hour(dt):
    dt = _utc(dt)
    if dt.minute or dt.second or dt.microsecond:
        raise ValueError('range boundaries must align to UTC hours')
    return dt


class BinanceBackfill:
    def __init__(self, history: HistoryStore, *, fetcher=fetch_binance, clock=None):
        self.history, self.fetcher = history, fetcher
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        with history._lock:
            history._conn.executescript(SCHEMA)
            history._conn.commit()

    def create_job(self, instrument: str, start: datetime, end: datetime) -> str:
        start, end, now = _hour(start), _hour(end), _utc(self.clock())
        if instrument not in SUPPORTED_INSTRUMENTS or end <= start or end > now:
            raise ValueError('unsupported instrument or invalid/not-yet-closed range')
        key = '|'.join((SOURCE, instrument, _iso(start), _iso(end), '1h'))
        job = hashlib.sha256(key.encode()).hexdigest()
        h = self.history
        with h._lock, h._conn:
            h._conn.execute('INSERT OR IGNORE INTO backfill_jobs VALUES(?,?,?,?,?,?,?,?,?)',
                (job, instrument, SOURCE, _iso(start), _iso(end), _iso(start), 'PENDING', _iso(now), ''))
        return job

    def get_job(self, job_id: str) -> dict:
        with self.history._lock:
            row = self.history._conn.execute('SELECT job_id,instrument_id,source,start_ts,end_ts,next_ts,status,updated_ts,last_error FROM backfill_jobs WHERE job_id=?', (job_id,)).fetchone()
        if not row:
            raise KeyError(job_id)
        return dict(zip(('job_id','instrument_id','source','start_ts','end_ts','next_ts','status','updated_ts','last_error'), row))

    def run_page(self, job_id: str, *, page_hours: int = 500) -> dict:
        if isinstance(page_hours, bool) or not isinstance(page_hours, int) or not 1 <= page_hours <= 1000:
            raise ValueError('page_hours must be 1..1000')
        job = self.get_job(job_id)
        if job['status'] == 'COMPLETE':
            return job
        start = datetime.fromisoformat(job['next_ts'])
        end = min(datetime.fromisoformat(job['end_ts']), start + timedelta(hours=page_hours))
        requested = _utc(self.clock())
        if end > requested:
            raise ValueError('range is not closed at request time')
        params = {'symbol':job['instrument_id'].split('.')[0], 'interval':'1h',
                  'startTime':int(start.timestamp()*1000), 'endTime':int(end.timestamp()*1000)-1,
                  'limit':int((end-start).total_seconds()/INTERVAL)}
        description = ENDPOINT + '?' + urlencode(params)
        raw = None
        metadata = None
        try:
            response = self.fetcher(description)
            if isinstance(response, ProviderResponse):
                metadata = response
                if response.status != 200 or response.endpoint != ENDPOINT:
                    raise HistoryError('invalid transport metadata')
                raw = response.body
            else:
                raw = response
            received = _utc(self.clock())
            if received < requested:
                raise HistoryError('clock moved backwards')
            if not isinstance(raw, bytes) or len(raw) > MAX_RESPONSE:
                raw = None
                raise HistoryError('invalid or oversized response')
            rows = json.loads(raw.decode('utf-8'))
            count = params['limit']
            if not isinstance(rows, list) or len(rows) != count:
                raise HistoryError('missing or excess bars in requested window')
            bars = []
            for i, r in enumerate(rows):
                if not isinstance(r, list) or len(r) < 7 or isinstance(r[0], bool) or not isinstance(r[0], int):
                    raise HistoryError('malformed kline')
                expected_ms = params['startTime'] + i * INTERVAL * 1000
                if r[0] != expected_ms or r[6] != expected_ms + INTERVAL*1000 - 1:
                    raise HistoryError('irregular timestamp, missing hour or invalid close time')
                bars.append(Bar(job['instrument_id'], start+timedelta(hours=i),
                    float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5]), i+1, SOURCE))
            def commit_receipt(conn, ids):
                cursor = conn.execute('UPDATE backfill_jobs SET next_ts=?, status=?, updated_ts=?, last_error=? WHERE job_id=? AND next_ts=? AND status<>?',
                    (_iso(end), 'COMPLETE' if _iso(end)==job['end_ts'] else 'PENDING', _iso(received), '', job_id, job['next_ts'], 'COMPLETE'))
                if cursor.rowcount != 1:
                    raise HistoryError('job advanced concurrently')
                rid = conn.execute('INSERT INTO backfill_receipts(job_id,requested_ts,received_ts,start_ts,end_ts,request_description,body_sha256,body,outcome) VALUES(?,?,?,?,?,?,?,?,?)',
                    (job_id, _iso(requested), _iso(received), _iso(start), _iso(end), description,
                     hashlib.sha256(raw).hexdigest(), raw, 'ACCEPTED')).lastrowid
                conn.executemany('INSERT INTO backfill_receipt_observations VALUES(?,?)', [(rid, oid) for oid in ids])
                if metadata is not None:
                    conn.execute('INSERT INTO backfill_transport_receipts VALUES(?,?,?,?,?,?)',
                        (rid, metadata.status, metadata.endpoint, metadata.content_type, 'binance-klines-1h@1', 'UNVERIFIED_TRANSPORT_CLAIM'))
            saved = self.history.append_bars(job['instrument_id'], SOURCE, INTERVAL, bars,
                classification='HISTORICAL', received_at=received, _after_append=commit_receipt)
            return {**self.get_job(job_id), 'added':saved['added'], 'duplicates':saved['duplicates']}
        except Exception as exc:
            # Store only exception class, never URLs, headers, or credentials from exceptions.
            now = _utc(self.clock())
            error_code = ('HTTP_' + str(exc.status)) if isinstance(exc, ProviderHTTPError) else type(exc).__name__
            h = self.history
            with h._lock, h._conn:
                update = h._conn.execute("UPDATE backfill_jobs SET status='FAILED', updated_ts=?, last_error=? WHERE job_id=? AND next_ts=? AND status<>'COMPLETE'",
                    (_iso(now), error_code, job_id, job['next_ts']))
                if update.rowcount:
                    h._conn.execute('INSERT INTO acquisition_attempts(attempted_ts,instrument_id,source,interval_seconds,status,detail) VALUES(?,?,?,?,?,?)',
                        (_iso(now), job['instrument_id'], SOURCE, INTERVAL, 'FAILED', error_code))
                    if isinstance(raw, bytes) and len(raw) <= MAX_RESPONSE:
                        rid = h._conn.execute('INSERT INTO backfill_receipts(job_id,requested_ts,received_ts,start_ts,end_ts,request_description,body_sha256,body,outcome) VALUES(?,?,?,?,?,?,?,?,?)',
                            (job_id, _iso(requested), _iso(now), _iso(start), _iso(end), description, hashlib.sha256(raw).hexdigest(), raw, 'REJECTED')).lastrowid
                        if metadata is not None:
                            h._conn.execute('INSERT INTO backfill_transport_receipts VALUES(?,?,?,?,?,?)',
                                (rid, metadata.status, metadata.endpoint, metadata.content_type, 'binance-klines-1h@1', 'UNVERIFIED_TRANSPORT_CLAIM'))
            return self.get_job(job_id)


def main():
    parser = argparse.ArgumentParser(description='Resumable hourly Binance spot backfill; provider identity unverified')
    parser.add_argument('--db', required=True)
    parser.add_argument('--instrument', choices=SUPPORTED_INSTRUMENTS, required=True)
    parser.add_argument('--start', required=True, help='inclusive UTC ISO timestamp')
    parser.add_argument('--end', required=True, help='exclusive UTC ISO timestamp')
    parser.add_argument('--page-hours', type=int, default=500)
    parser.add_argument('--pause-seconds', type=float, default=1.0)
    args = parser.parse_args()
    if args.db == ':memory:' or not 1 <= args.pause_seconds <= 3600:
        parser.error('persistent database and pause-seconds >= 1 required')
    h = HistoryStore(args.db)
    try:
        worker = BinanceBackfill(h)
        job = worker.create_job(args.instrument, datetime.fromisoformat(args.start), datetime.fromisoformat(args.end))
        while True:
            result = worker.run_page(job, page_hours=args.page_hours)
            print(json.dumps(result), flush=True)
            if result['status'] in ('FAILED', 'COMPLETE'):
                return 0 if result['status'] == 'COMPLETE' else 1
            time.sleep(args.pause_seconds)
    finally:
        h.close()


if __name__ == '__main__':
    raise SystemExit(main())
