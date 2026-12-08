"""Archive-first research cycle; no generated bars, no execution or promotion."""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timedelta, timezone

from . import research
from .accountability import PredictionLedger
from .history_store import HistoryStore, HistoryError, _utc
from .market_data import Bar, Quote
from .verification import verify

# Only the acquisition worker's continuous markets have a declared schedule.
SUPPORTED = {'BTCUSDT.SPOT', 'ETHUSDT.SPOT'}
INTERVAL = 3600


def archive_cycle(history: HistoryStore, instrument_id: str, source: str, *,
                  now: datetime = None, n_bars: int = 120) -> dict:
    now = _utc(now or datetime.now(timezone.utc))
    if instrument_id not in SUPPORTED or not source or not 60 <= n_bars <= 720:
        raise HistoryError('unsupported instrument, source or lookback')
    # Read only observations received by the decision cutoff. Never use a
    # caller-supplied backdated timestamp from the HTTP interface.
    rows = history.query(instrument_id, source, INTERVAL,
                         start=now-timedelta(seconds=INTERVAL*(n_bars+2)),
                         end=now, as_of=now)[-n_bars:]
    base = {'instrument_id': instrument_id, 'source': source,
            'observation_cutoff': now.isoformat(), 'is_no_trade': True,
            'paper_order': None, 'mode': 'ARCHIVE_RESEARCH_ONLY',
            'verified_real_data_eligible': False,
            'verification_note': 'No independent provider attestation or verified-real scoring path is implemented.'}
    if len(rows) < n_bars:
        return {**base, 'state': 'INSUFFICIENT_EVIDENCE', 'reason': 'INSUFFICIENT_ARCHIVED_BARS'}
    times = [datetime.fromisoformat(r['open_ts']) for r in rows]
    if any((b-a).total_seconds() != INTERVAL for a, b in zip(times, times[1:])):
        return {**base, 'state': 'INSUFFICIENT_EVIDENCE', 'reason': 'ARCHIVE_GAP_OR_IRREGULAR_SESSION'}
    if now >= times[-1] + timedelta(seconds=2*INTERVAL):
        return {**base, 'state': 'INSUFFICIENT_EVIDENCE', 'reason': 'STALE_ENTRY_BAR'}
    if len({r['classification'] for r in rows}) != 1:
        return {**base, 'state': 'INSUFFICIENT_EVIDENCE', 'reason': 'MIXED_CLASSIFICATION'}
    if any(r['volume'] <= 0 for r in rows):
        return {**base, 'state': 'INSUFFICIENT_EVIDENCE', 'reason': 'ZERO_VOLUME_OR_UNVERIFIED_HALT'}
    with history._lock:
        for row in rows:
            if history._conn.execute("SELECT 1 FROM historical_conflicts WHERE original_observation_id=? AND observed_ts<=? LIMIT 1", (row['observation_id'], now.isoformat(timespec='microseconds'))).fetchone():
                return {**base, 'state': 'INSUFFICIENT_EVIDENCE', 'reason': 'CONFLICTING_ARCHIVED_OBSERVATION'}
    bars = [Bar(instrument_id, t, r['open'], r['high'], r['low'], r['close'],
                r['volume'], seq=i+1, source=r['source']) for i,(t,r) in enumerate(zip(times,rows))]
    # Derived quote is explicitly non-executable. This code never places orders.
    close = bars[-1].close
    quote = Quote(instrument_id, close*(1-0.0001), close*(1+0.0001), now,
                  len(bars)+1, 'DERIVED_FROM_'+source, now)
    packet = research.build_candidate(bars, quote)
    if packet is None:
        return {**base, 'state': 'OBSERVING', 'reason': 'NO_CANDIDATE'}
    # The original research helper's replay-specific lineage is not applicable.
    packet['horizon'] = '20 hourly bars opening at or after the forecast'
    packet['evidence'] = [{'source': source, 'event_time': rows[-1]['open_ts'],
                           'claim': packet['hypothesis'], 'data_lineage': [r['observation_id'] for r in rows],
                           'reliability': 'unverified archive source'}]
    report = verify(packet, bars, quote, data_issues=['MODELLED_QUOTE_NOT_EXECUTABLE'])
    quant = next((r for r in report['discipline_reports'] if r['discipline']=='QUANTITATIVE'), {})
    p_up = quant.get('evidence', {}).get('p_up_uncalibrated')
    if p_up is None:
        return {**base, 'state': 'INSUFFICIENT_EVIDENCE', 'reason': 'PROBABILITY_UNAVAILABLE'}
    probability = p_up if packet['side'] == 'BUY' else 1-p_up
    entry_id = rows[-1]['observation_id']
    # One forecast per entry observation / strategy / model / horizon, even if
    # cycles are repeated or the service restarts. No past forecast is rewritten.
    key = '|'.join((instrument_id, entry_id, packet['strategy_id'], packet['model_version'], '20'))
    pred_id = 'ap-' + hashlib.sha256(key.encode()).hexdigest()
    ledger = PredictionLedger(history)
    try:
        prediction = ledger.create(prediction_id=pred_id, prediction_ts=now, observation_cutoff=now,
            instrument_id=instrument_id, entry_observation_id=entry_id,
            observation_ids=[r['observation_id'] for r in rows], horizon_bars=20,
            direction=packet['side'], probability=probability,
            expected_movement_bps=packet['expected_edge_bps'], model_version=packet['model_version'],
            strategy_id=packet['strategy_id'], evidence=packet['evidence'],
            contradictory_evidence=report['gates']['9_adversarial_review']['counter_evidence'],
            regime=report['regime']['regime'], confidence=quant.get('confidence'),
            uncertainty='Probability proxy is uncalibrated; no independent OOS evidence.',
            market_conditions={'regime': report['regime'], 'verification_state': report['state'],
                               'verification_reasons': report['reasons'],
                               'quote': 'derived from close, not executable'})
        status = 'CREATED'
    except sqlite3.IntegrityError:
        try:
            prediction = ledger.get(pred_id)['prediction']
        except KeyError:
            # Do not mask a different integrity failure as an idempotent retry.
            raise
        status = 'ALREADY_EXISTS'
    return {**base, 'state': report['state'], 'reason': 'ARCHIVED_RESEARCH_PREDICTION',
            'prediction_status': status, 'prediction': prediction, 'verification': report,
            'note': 'Source identity is not independently verified. Synthetic data are test only; no paper order is submitted.'}
