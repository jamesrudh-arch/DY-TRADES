"""Transactional local paper state and event journal; not an exchange or off-host backup.

One event and its resulting complete paper state are committed in one SQLite
transaction. Writers use optimistic sequence checks, so a stale second process
fails rather than overwriting another process's state. The hash chain detects
accidental corruption; a database owner can rewrite it and its triggers.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import threading
from dataclasses import asdict
from datetime import datetime, timezone

from . import instruments as inst_mod
from .market_data import validate_quote
from .paper import Fill, Order, PaperEngine, Position, VirtualAccount
from .risk import OrderIntent, RiskGate, RiskVerdict

SCHEMA = """
CREATE TABLE IF NOT EXISTS paper_events(
 seq INTEGER PRIMARY KEY, ts TEXT NOT NULL, kind TEXT NOT NULL,
 detail TEXT NOT NULL, snapshot TEXT NOT NULL, previous_hash TEXT NOT NULL,
 event_hash TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS paper_events_no_replace BEFORE INSERT ON paper_events
WHEN EXISTS(SELECT 1 FROM paper_events WHERE seq=NEW.seq)
BEGIN SELECT RAISE(ABORT, 'paper events are append only'); END;
CREATE TRIGGER IF NOT EXISTS paper_events_no_update BEFORE UPDATE ON paper_events
BEGIN SELECT RAISE(ABORT, 'paper events are append only'); END;
CREATE TRIGGER IF NOT EXISTS paper_events_no_delete BEFORE DELETE ON paper_events
BEGIN SELECT RAISE(ABORT, 'paper events are append only'); END;
"""

class PaperJournalError(RuntimeError):
    pass


class PaperRiskRejected(PaperJournalError):
    def __init__(self, verdict):
        self.verdict = verdict
        super().__init__('paper order rejected by deterministic risk gate')


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _digest(seq, ts, kind, detail, snapshot, previous):
    return hashlib.sha256(_json([seq, ts, kind, detail, snapshot, previous]).encode()).hexdigest()


def _snapshot(engine):
    return {'version': 1, 'latency_ticks': engine.latency_ticks,
            'quote_cursors': getattr(engine, '_quote_cursors', {}),
            'kill_switch_active': getattr(engine, '_kill_switch_active', False),
            'accounts': {key: asdict(value) for key, value in engine.accounts.items()},
            'orders': {key: asdict(value) for key, value in engine.orders.items()},
            'pending': [[order.client_order_id, ticks, vol] for order, ticks, vol in engine._pending]}


def _check_quote(quote):
    # Replay is evaluated at its labelled event time for deterministic tests.
    # Other quotes use wall time; this is NOT independent clock verification.
    now = quote.ts if quote.source in ('SYNTHETIC_REPLAY', 'SYNTHETIC_REPLAY(fallback)') else None
    if validate_quote(quote, now=now):
        raise PaperJournalError('invalid or stale paper quote')


def _restore(data):
    if data.get('version') != 1:
        raise PaperJournalError('unsupported paper state version')
    engine = PaperEngine(latency_ticks=data['latency_ticks'])
    kill_switch = data.get('kill_switch_active', False)
    if not isinstance(kill_switch, bool):
        raise PaperJournalError('invalid persisted kill switch')
    engine._kill_switch_active = kill_switch
    cursors = data.get('quote_cursors', {})
    if not isinstance(cursors, dict):
        raise PaperJournalError('invalid quote cursors')
    engine._quote_cursors = cursors
    for key, value in data['accounts'].items():
        value = dict(value)
        value['positions'] = {iid: Position(**pos) for iid, pos in value['positions'].items()}
        acct = VirtualAccount(**value)
        if key != acct.account_id:
            raise PaperJournalError('account identity mismatch')
        engine.accounts[key] = acct
    for key, value in data['orders'].items():
        value = dict(value)
        value['fills'] = [Fill(**fill) for fill in value['fills']]
        order = Order(**value)
        if key != order.client_order_id or order.account_id not in engine.accounts:
            raise PaperJournalError('order identity mismatch')
        engine.orders[key] = order
    for order_id, ticks, volume in data['pending']:
        order = engine.orders[order_id]
        if order.state != 'SUBMITTED' or ticks <= 0:
            raise PaperJournalError('invalid pending order')
        engine._pending.append([order, ticks, volume])
    return engine


class DurablePaperEngine:
    """PaperEngine facade backed by the application's SQLite Store.

    Returned account/order objects are copies: changes must go through this
    facade. New submissions run the configured deterministic risk gate against
    current journal state before any simulated fill.
    """
    def __init__(self, store, risk_gate=None):
        self.store = store
        self.risk = risk_gate or RiskGate()
        self._lock = threading.RLock()
        with store._lock:
            store._conn.executescript(SCHEMA)
            rows = store._conn.execute('SELECT seq,ts,kind,detail,snapshot,previous_hash,event_hash FROM paper_events ORDER BY seq').fetchall()
            order_rows = store._conn.execute('SELECT client_order_id,payload FROM orders').fetchall()
        self.sequence, self.last_hash = 0, ''
        self._intents = {}
        self._engine = PaperEngine()
        if rows:
            try:
                for seq, ts, kind, detail, snapshot, previous, digest in rows:
                    if seq != self.sequence + 1 or previous != self.last_hash or digest != _digest(seq, ts, kind, detail, snapshot, previous):
                        raise PaperJournalError('paper journal integrity failure')
                    if kind == 'paper_order':
                        intent = json.loads(detail)['intent']
                        order_id = intent['client_order_id']
                        if order_id in self._intents:
                            raise PaperJournalError('duplicate paper order event')
                        self._intents[order_id] = intent
                    self.sequence, self.last_hash = seq, digest
                self._engine = _restore(json.loads(rows[-1][4]))
                if set(self._engine.orders) != set(self._intents):
                    raise PaperJournalError('paper order history mismatch')
                view = {order_id: json.loads(payload) for order_id, payload in order_rows}
                expected = {order_id: order.to_dict() for order_id, order in self._engine.orders.items()}
                if view != expected:
                    raise PaperJournalError('paper order view does not match journal')
            except (TypeError, ValueError, KeyError) as exc:
                raise PaperJournalError('paper journal cannot be restored') from exc
        elif order_rows:
            raise PaperJournalError('legacy orders exist without recoverable paper state; manual reconciliation required')
        self.risk.policy.kill_switch_active = self.kill_switch_active
        for order_id in self._engine.orders:
            self.risk.register_seen(order_id)

    @property
    def accounts(self):
        with self._lock: return copy.deepcopy(self._engine.accounts)

    @property
    def orders(self):
        with self._lock: return copy.deepcopy(self._engine.orders)

    @property
    def kill_switch_active(self):
        with self._lock: return getattr(self._engine, '_kill_switch_active', False)

    def set_kill_switch(self, active, confirm=''):
        if not isinstance(active, bool):
            raise ValueError('kill switch must be boolean')
        if not active and confirm != 'CONFIRM':
            raise ValueError('kill-switch reset requires confirmation')
        def change(engine):
            engine._kill_switch_active = active
        # Serialize policy and durable state, so a concurrent reset cannot clear
        # a stop that commits afterward. If persistence fails while stopping,
        # keep the in-memory policy stopped as a fail-closed measure.
        with self._lock:
            if active:
                self.risk.emergency_stop()
            self._apply('risk_kill_switch', {'active': active}, change)
            self.risk.policy.kill_switch_active = active

    def get_account(self, account_id):
        with self._lock: return copy.deepcopy(self._engine.get_account(account_id))

    def _apply(self, kind, detail, action):
        with self._lock:
            candidate = copy.deepcopy(self._engine)
            result = action(candidate)
            before_orders = {key: asdict(value) for key, value in self._engine.orders.items()}
            changed_orders = [key for key, order in candidate.orders.items()
                              if before_orders.get(key) != asdict(order)]
            snap = _json(_snapshot(candidate))
            detail_json = _json(detail)
            store = self.store
            with store._lock:
                conn = store._conn
                try:
                    conn.execute('BEGIN IMMEDIATE')
                    latest = conn.execute('SELECT seq,event_hash FROM paper_events ORDER BY seq DESC LIMIT 1').fetchone()
                    if (latest or (0, '')) != (self.sequence, self.last_hash):
                        raise PaperJournalError('paper state changed by another writer; restart and reconcile')
                    seq, ts = self.sequence + 1, store._now()
                    digest = _digest(seq, ts, kind, detail_json, snap, self.last_hash)
                    conn.execute('INSERT INTO paper_events VALUES(?,?,?,?,?,?,?)',
                                 (seq, ts, kind, detail_json, snap, self.last_hash, digest))
                    for order_id in changed_orders:
                        order = candidate.orders[order_id].to_dict()
                        conn.execute('INSERT OR REPLACE INTO orders VALUES(?,?,?,?,?,?)',
                                     (order_id, ts, order['account_id'], order['instrument_id'], order['state'], _json(order)))
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise
            self._engine, self.sequence, self.last_hash = candidate, seq, digest
            return copy.deepcopy(result)

    def create_account(self, account_id, cohort, strategy_id, model_version, cash=100_000.0, quote_currency='USD'):
        with self._lock:
            if account_id in self._engine.accounts:
                raise PaperJournalError('account already exists')
            return self._apply('account_created', {'account_id': account_id},
                lambda engine: engine.create_account(account_id, cohort, strategy_id, model_version, cash, quote_currency))

    def _exposures(self, account, instrument_id, quote, marks):
        available = dict(marks or {})
        available[instrument_id] = quote.mid
        gross = 0.0
        for iid, pos in account.positions.items():
            try:
                if isinstance(pos.qty, bool) or not math.isfinite(pos.qty):
                    raise ValueError('invalid quantity')
                if not pos.qty:
                    continue
                mark = available.get(iid)
                if isinstance(mark, bool) or not isinstance(mark, (int, float)) or not math.isfinite(mark) or mark <= 0:
                    raise ValueError('missing mark')
                gross += abs(pos.qty) * mark * inst_mod.get(iid).contract_multiplier
            except (ValueError, OverflowError, KeyError, TypeError):
                return float('inf'), float('inf')
        position = account.positions.get(instrument_id)
        try:
            position_notional = abs(position.qty if position else 0.0) * quote.mid * inst_mod.get(instrument_id).contract_multiplier
        except (ValueError, OverflowError, KeyError, TypeError):
            return float('inf'), float('inf')
        return position_notional, gross

    def _validate_filled_state(self, engine, order_id, quote, marks):
        """Check simulated fills on the uncommitted copy before publication.

        The simulator records fill prices rounded to eight decimal places. Add
        half a rounding unit when checking execution notional, conservatively.
        Current position exposure is marked at the supplied quote/marks, which
        do not themselves attest source identity or freshness.
        """
        order = engine.orders[order_id]
        previous = self._engine.orders.get(order_id)
        if len(order.fills) <= (len(previous.fills) if previous else 0):
            return
        account = engine.get_account(order.account_id)
        position, gross = self._exposures(account, order.instrument_id, quote, marks)
        try:
            multiplier = inst_mod.get(order.instrument_id).contract_multiplier
            executed = sum(fill.qty * (fill.price + 0.000000005) * multiplier for fill in order.fills)
            reasons = []
            if not math.isfinite(account.cash) or account.cash < 0:
                reasons.append('POST_FILL_INSUFFICIENT_CASH')
            if not math.isfinite(executed) or executed > self.risk.policy.max_order_notional:
                reasons.append('POST_FILL_ORDER_NOTIONAL_LIMIT')
            if not math.isfinite(position) or position > self.risk.policy.max_position_notional:
                reasons.append('POST_FILL_POSITION_LIMIT')
            if not math.isfinite(gross) or gross > self.risk.policy.max_gross_exposure:
                reasons.append('POST_FILL_GROSS_EXPOSURE_LIMIT')
        except (TypeError, ValueError, OverflowError, KeyError):
            reasons = ['POST_FILL_INVALID_STATE']
        if reasons:
            raise PaperRiskRejected(RiskVerdict(False, reasons, {'post_fill_validation': False}))

    def submit(self, intent, quote, assumed_volume=10_000.0, *, marks=None):
        result, _ = self.submit_checked(intent, quote, assumed_volume, marks=marks)
        return result

    def submit_checked(self, intent, quote, assumed_volume=10_000.0, *, marks=None):
        """Risk-check new orders against current state before changing it.

        Marks for every open position must be supplied; the submitted quote is
        the only implicit mark. Marks still need independently verified origin.
        """
        if intent.mode != 'PAPER':
            raise PaperJournalError('paper journal rejects non-paper intent')
        _check_quote(quote)
        if intent.instrument_id != quote.instrument_id:
            raise PaperJournalError('paper quote instrument mismatch')
        with self._lock:
            if self.kill_switch_active or self.risk.policy.kill_switch_active:
                raise PaperJournalError('paper kill switch active')
            submitted = asdict(intent)
            if intent.client_order_id in self._engine.orders:
                if self._intents.get(intent.client_order_id) != submitted:
                    raise PaperJournalError('client order ID reused with different intent')
                with self.store._lock:
                    latest = self.store._conn.execute('SELECT seq,event_hash FROM paper_events ORDER BY seq DESC LIMIT 1').fetchone()
                if (latest or (0, '')) != (self.sequence, self.last_hash):
                    raise PaperJournalError('paper state changed by another writer; restart and reconcile')
                return copy.deepcopy(self._engine.orders[intent.client_order_id]), None
            # Until pending exposure reservations are implemented, do not
            # accept another order for an account with unresolved orders.
            if any(o.account_id == intent.account_id and o.state in ('SUBMITTED', 'WORKING', 'PARTIALLY_FILLED')
                   for o in self._engine.orders.values()):
                raise PaperJournalError('outstanding paper order requires reconciliation')
            account = self._engine.get_account(intent.account_id)
            position_notional, gross = self._exposures(account, intent.instrument_id, quote, marks)
            now = quote.ts if quote.source in ('SYNTHETIC_REPLAY', 'SYNTHETIC_REPLAY(fallback)') else None
            verdict = self.risk.evaluate(intent, account_cash=account.cash,
                                         position_notional=position_notional, gross_exposure=gross,
                                         quote=quote, now=now, reserve_id=False)
            if not verdict.approved:
                self._apply('paper_risk_rejected', {'client_order_id': str(intent.client_order_id)[:100],
                            'reasons': verdict.reasons}, lambda engine: None)
                raise PaperRiskRejected(verdict)
            def simulate(engine):
                result = engine.submit(intent, quote, assumed_volume)
                self._validate_filled_state(engine, intent.client_order_id, quote, marks)
                return result
            try:
                result = self._apply('paper_order', {'intent': submitted, 'quote': quote.to_dict(),
                                                     'assumed_volume': assumed_volume, 'risk_verdict': verdict.to_dict()}, simulate)
            except PaperRiskRejected as rejected:
                self._apply('paper_risk_rejected', {'client_order_id': intent.client_order_id,
                            'reasons': rejected.verdict.reasons, 'stage': 'post_fill'}, lambda engine: None)
                raise
            self._intents[intent.client_order_id] = submitted
            self.risk.register_seen(intent.client_order_id)
            return result, verdict

    def check_expiry(self, account_id, quote):
        _check_quote(quote)
        return self._apply('expiry_check', {'account_id': account_id, 'quote': quote.to_dict()},
                           lambda engine: engine.check_expiry(account_id, quote))

    def on_quote(self, quote, assumed_volume=10_000.0, *, marks=None):
        _check_quote(quote)
        if not isinstance(quote.source, str) or not quote.source or not isinstance(quote.seq, int) or isinstance(quote.seq, bool) or quote.seq < 0:
            raise PaperJournalError('invalid quote identity')
        key = _json([quote.source, quote.instrument_id])
        event = {'ts': quote.ts.astimezone(timezone.utc).isoformat(), 'seq': quote.seq,
                 'bid': quote.bid, 'ask': quote.ask}
        with self._lock:
            # Pending orders must not fill while the persisted stop is active.
            if self.kill_switch_active or self.risk.policy.kill_switch_active:
                raise PaperJournalError('paper kill switch active')
            last = getattr(self._engine, '_quote_cursors', {}).get(key)
            if last:
                if event == last:
                    with self.store._lock:
                        latest = self.store._conn.execute('SELECT seq,event_hash FROM paper_events ORDER BY seq DESC LIMIT 1').fetchone()
                    if (latest or (0, '')) != (self.sequence, self.last_hash):
                        raise PaperJournalError('paper state changed by another writer; restart and reconcile')
                    return []
                if (datetime.fromisoformat(event['ts']) <= datetime.fromisoformat(last['ts']) or
                    (event['seq'] > 0 and last['seq'] > 0 and event['seq'] <= last['seq'])):
                    raise PaperJournalError('duplicate, conflicting or out-of-order quote')
            advance_verdicts = {}
            outstanding = [o for o in self._engine.orders.values()
                           if o.state in ('SUBMITTED', 'WORKING', 'PARTIALLY_FILLED')]
            # Old journals may contain multiple pending orders per account.
            # They must be reconciled rather than filled without reservations.
            for order in outstanding:
                if order.instrument_id != quote.instrument_id:
                    continue
                if sum(other.account_id == order.account_id for other in outstanding) != 1:
                    raise PaperJournalError('multiple outstanding orders require reconciliation')
                original = self._intents.get(order.client_order_id)
                if original is None:
                    raise PaperJournalError('missing pending order intent')
                intent = OrderIntent(**{**original, 'qty': order.remaining})
                account = self._engine.get_account(order.account_id)
                position_notional, gross = self._exposures(account, order.instrument_id, quote, marks)
                now = quote.ts if quote.source in ('SYNTHETIC_REPLAY', 'SYNTHETIC_REPLAY(fallback)') else None
                # A fresh gate checks the remaining order without treating the
                # already accepted client ID as a duplicate.
                verdict = RiskGate(self.risk.policy).evaluate(intent, account_cash=account.cash,
                    position_notional=position_notional, gross_exposure=gross, quote=quote, now=now)
                if not verdict.approved:
                    self._apply('paper_risk_rejected', {'client_order_id': order.client_order_id,
                                'reasons': verdict.reasons, 'stage': 'quote_advance'}, lambda engine: None)
                    raise PaperRiskRejected(verdict)
                advance_verdicts[order.client_order_id] = verdict.to_dict()
            def advance(engine):
                touched = engine.on_quote(quote, assumed_volume)
                for order in touched:
                    self._validate_filled_state(engine, order.client_order_id, quote, marks)
                if not hasattr(engine, '_quote_cursors'):
                    engine._quote_cursors = {}
                engine._quote_cursors[key] = event
                return touched
            try:
                return self._apply('paper_quote', {'quote': quote.to_dict(), 'assumed_volume': assumed_volume,
                                                   'risk_verdicts': advance_verdicts}, advance)
            except PaperRiskRejected as rejected:
                self._apply('paper_risk_rejected', {'instrument_id': quote.instrument_id,
                            'reasons': rejected.verdict.reasons, 'stage': 'quote_post_fill'}, lambda engine: None)
                raise

    def cancel(self, client_order_id):
        return self._apply('paper_cancel', {'client_order_id': client_order_id},
                           lambda engine: engine.cancel(client_order_id))

    def accrue_funding(self, account_id, marks, funding_rate_bps, periods=1):
        return self._apply('paper_funding', {'account_id': account_id, 'marks': marks,
                                            'rate_bps': funding_rate_bps, 'periods': periods},
                           lambda engine: engine.accrue_funding(account_id, marks, funding_rate_bps, periods))

    def accrue_financing(self, account_id, marks, annual_rate_pct=5.0, borrow_rate_pct=7.0, days=1):
        return self._apply('paper_financing', {'account_id': account_id, 'marks': marks,
                           'annual_rate_pct': annual_rate_pct, 'borrow_rate_pct': borrow_rate_pct, 'days': days},
                           lambda engine: engine.accrue_financing(account_id, marks, annual_rate_pct, borrow_rate_pct, days))
