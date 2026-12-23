"""Supervised local archive research lifecycle; never certifies provider origin."""
import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nexus_ai.staging_security import _private_file, environment
from nexus_ai.history_store import HistoryStore
from nexus_ai.archive_workflow import archive_cycle
from nexus_ai.accountability import PredictionLedger


def run(path, instrument, source, action):
    if environment() != 'staging': raise ValueError('staging environment required')
    p=Path(path); _private_file(p,must_exist=True)
    history=HistoryStore(p)
    try:
        now=datetime.now(timezone.utc)
        if action == 'cycle':
            result=archive_cycle(history,instrument,source,now=now)
        else:
            # Resolver scans all pending predictions; use a dedicated archive.
            result=PredictionLedger(history).resolve_pending(now=now)
        return {'schema':'dy-archive-research-evidence@1','action':action,
                'as_of_utc':now.isoformat(),'instrument':instrument,'source':source,
                'resolve_scope':'ALL_PENDING_IN_ARCHIVE' if action == 'resolve' else 'NOT_APPLICABLE',
                'acceptance':'NOT_ACCEPTED','verified_real_data_eligible':False,
                'result':result,'note':'Local lifecycle only; no provider-origin or verified-real evidence.'}
    finally: history.close()


def main():
    p=argparse.ArgumentParser(description='Run supervised paper-only archive lifecycle and emit unverified JSON')
    p.add_argument('--db',required=True); p.add_argument('--instrument',required=True,choices=['BTCUSDT.SPOT','ETHUSDT.SPOT'])
    p.add_argument('--source',required=True,choices=['BINANCE_PUBLIC','KRAKEN_PUBLIC'])
    p.add_argument('--action',required=True,choices=['cycle','resolve'])
    a=p.parse_args()
    try:
        print(json.dumps(run(a.db,a.instrument,a.source,a.action),default=str,indent=2))
        return 0
    except (ValueError,OSError,sqlite3.Error):
        print(json.dumps({'schema':'dy-archive-research-evidence@1','acceptance':'NOT_ACCEPTED','error':'operation unavailable or invalid'}))
        return 1

if __name__=='__main__':sys.exit(main())
