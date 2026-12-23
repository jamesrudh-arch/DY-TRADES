"""Supervised, research-only continuous acquisition monitor.

This process never submits paper/live orders and never claims provider origin.
It joins the existing acquisition worker and archive research path; real feed,
trusted-clock and independent acceptance remain prerequisites for a paper pilot.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import threading
from pathlib import Path

from .acquisition import AcquisitionWorker, ClockDiscontinuity
from .archive_workflow import archive_cycle
from .history_store import HistoryStore
from .real_data import BinanceRestFeed, KrakenFeed
from .store import Store


class PaperMonitor:
    def __init__(self, worker, ledger):
        self.worker, self.ledger = worker, ledger

    def run_once(self):
        results = []
        for acquired in self.worker.run_once():
            item = {'instrument_id': acquired['instrument_id'],
                    'acquisition_status': acquired['status'],
                    'source': acquired.get('source'), 'state': 'INSUFFICIENT_EVIDENCE',
                    'reason': acquired.get('reason', 'DATA_UNAVAILABLE'),
                    'is_no_trade': True, 'paper_order': None,
                    'verified_real_data_eligible': False}
            if acquired['status'] == 'OK' and not self.worker.clock_fault:
                try:
                    research = archive_cycle(self.worker.store, acquired['instrument_id'],
                                             acquired['source'], now=self.worker.checked_time())
                    item.update(state=research['state'], reason=research.get('reason'),
                                prediction_status=research.get('prediction_status'))
                except ClockDiscontinuity:
                    item.update(state='INSUFFICIENT_EVIDENCE', reason='CLOCK_DISCONTINUITY',
                                acquisition_status='FAILED')
                except Exception as exc:
                    # Exception messages can include provider information or secrets.
                    item.update(state='INSUFFICIENT_EVIDENCE', reason='ARCHIVE_RESEARCH_FAILED',
                                error_class=type(exc).__name__)
            self.ledger.log('paper_monitor_cycle', item)
            results.append(item)
        return results

    def run_forever(self, stop, period_seconds):
        if period_seconds < 60:
            raise ValueError('poll period must be at least 60 seconds')
        while not stop.is_set():
            self.run_once()
            if self.worker.clock_fault:
                return False
            stop.wait(period_seconds)
        return True


def main():
    parser = argparse.ArgumentParser(description='Supervised, research-only acquisition monitor; never submits orders')
    parser.add_argument('--archive', required=True)
    parser.add_argument('--ledger', required=True)
    parser.add_argument('--provider', action='append', choices=('binance','kraken'), required=True)
    parser.add_argument('--instrument', action='append', choices=('BTCUSDT.SPOT','ETHUSDT.SPOT'), required=True)
    parser.add_argument('--period-seconds', type=int, default=3600)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    if args.period_seconds < 60 or ':memory:' in (args.archive, args.ledger):
        parser.error('persistent databases and period of at least 60 seconds are required')
    archive_path, ledger_path = Path(args.archive), Path(args.ledger)
    if (archive_path.resolve() == ledger_path.resolve() or
        (archive_path.exists() and ledger_path.exists() and os.path.samefile(archive_path, ledger_path))):
        parser.error('archive and application ledger must be separate')
    archive = HistoryStore(args.archive)
    ledger = Store(args.ledger)
    try:
        providers = [BinanceRestFeed() if name == 'binance' else KrakenFeed() for name in args.provider]
        worker = AcquisitionWorker(archive, providers, args.instrument)
        monitor = PaperMonitor(worker, ledger)
        if args.once:
            results = monitor.run_once()
            print(json.dumps(results))
            return 0 if all(x['acquisition_status'] == 'OK' for x in results) else 1
        stop = threading.Event()
        def shutdown(_signum, _frame): stop.set()
        signal.signal(signal.SIGINT, shutdown)
        signal.signal(signal.SIGTERM, shutdown)
        return 0 if monitor.run_forever(stop, args.period_seconds) else 1
    finally:
        ledger.close()
        archive.close()

if __name__ == '__main__':
    raise SystemExit(main())
