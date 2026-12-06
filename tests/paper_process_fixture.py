"""Subprocess fixture exercises actual NexusEngine startup, not market connectivity."""
import json
import os
import sys
from datetime import datetime, timezone
from nexus_ai.engine import NexusEngine
from nexus_ai.market_data import Quote
from nexus_ai.risk import OrderIntent
from nexus_ai.store import Store

path, action = sys.argv[1:]
store = Store(path)
engine = NexusEngine(store)
order = OrderIntent('fixture-order-1', 'paper-champion-momentum', 'EURUSD.SPOT', 'BUY', 1000)
quote = Quote('EURUSD.SPOT', 1.08, 1.0801, datetime.now(timezone.utc), 1, 'SYNTHETIC_REPLAY')
if action == 'crash-after-fill':
    acct = engine.paper.get_account(order.account_id)
    verdict = engine.risk.evaluate(order, account_cash=acct.cash, position_notional=0,
                                   gross_exposure=0, quote=quote, now=quote.ts)
    if not verdict.approved: raise RuntimeError('fixture risk not approved')
    result = engine.paper.submit(order, quote, assumed_volume=100000)
    print(json.dumps({'order': result.to_dict(), 'account': engine.paper.get_account(order.account_id).to_dict(),
                      'sequence': engine.paper.sequence}), flush=True)
    os._exit(17)  # abrupt process loss after commit; no graceful store.close()
if action == 'inspect':
    acct = engine.paper.get_account(order.account_id)
    verdict = engine.risk.evaluate(order, account_cash=acct.cash, position_notional=0,
                                   gross_exposure=0, quote=quote, now=quote.ts)
    result = engine.paper.submit(order, quote, assumed_volume=100000)
    print(json.dumps({'order': result.to_dict(), 'account': acct.to_dict(),
                      'sequence': engine.paper.sequence, 'duplicate_risk_approved': verdict.approved}), flush=True)
    store.close()
