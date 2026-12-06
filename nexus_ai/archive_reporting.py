"""Cohort-separated archive forecast reports; descriptive, not validation."""
from __future__ import annotations
from collections import defaultdict
from .accountability import PredictionLedger
from .metrics import brier_score, log_loss, wilson_interval
from .models_eval import calibration_curve

MIN_DESCRIPTIVE_N = 30  # display threshold, not statistical certification


def _metrics(rows):
    n = len(rows)
    result = {'n': n, 'minimum_descriptive_n': MIN_DESCRIPTIVE_N,
              'status': 'INSUFFICIENT_SAMPLE' if n < MIN_DESCRIPTIVE_N else 'DESCRIPTIVE_ONLY_NOT_VALIDATED',
              'directional_accuracy': None, 'brier': None, 'log_loss': None,
              'calibration': None, 'mean_absolute_movement_error_bps': None}
    if n < MIN_DESCRIPTIVE_N:
        return result
    probs = [r['prediction']['probability_of_direction'] for r in rows]
    outcomes = [int(r['resolution']['correct']) for r in rows]
    errors = []
    for row in rows:
        p, r = row['prediction'], row['resolution']
        realised = (r['exit_close']/p['entry_close']-1)*10000 * (1 if p['direction']=='BUY' else -1)
        errors.append(abs(realised-p['expected_movement_bps']))
    result.update({'directional_accuracy': wilson_interval(sum(outcomes), n),
                   'brier': brier_score(probs, outcomes), 'log_loss': log_loss(probs, outcomes),
                   'calibration': calibration_curve(probs, outcomes),
                   'mean_absolute_movement_error_bps': round(sum(errors)/n,4)})
    return result


def prediction_report(ledger: PredictionLedger, *, max_records: int = 10000) -> dict:
    with ledger.history._lock:
        conn = ledger.history._conn
        total = conn.execute('SELECT COUNT(*) FROM archived_predictions').fetchone()[0]
        failed_attempts = conn.execute("SELECT COUNT(*) FROM archived_resolution_attempts WHERE status='ERROR'").fetchone()[0]
    rows = ledger.list(max_records)
    counts = {'total': total, 'resolved': 0, 'unresolved': 0, 'disputed': 0,
              'failed_resolution_attempts': failed_attempts, 'verified_real_data_predictions': 0,
              'synthetic_test_predictions': 0, 'unverified_historical_predictions': 0}
    groups = defaultdict(list)
    for row in rows:
        p, r, status = row['prediction'], row['resolution'], row['status']
        counts['resolved' if status == 'RESOLVED' else 'disputed' if status == 'DISPUTED' else 'unresolved'] += 1
        synthetic = p['classification'] == 'SYNTHETIC_REPLAY'
        counts['synthetic_test_predictions' if synthetic else 'unverified_historical_predictions'] += 1
        if status == 'RESOLVED':
            # Source and classification are both retained, never merged.
            groups[(p['source'], p['classification'])].append(row)
    truncated = total > len(rows)
    cohorts=[]
    if not truncated:
        for (source, classification), items in sorted(groups.items()):
            groupings={}
            for name, key in [('instrument', 'instrument_id'), ('asset_class','asset_class'),
                              ('strategy','strategy_id'), ('horizon','horizon_bars'), ('regime','regime')]:
                partitions=defaultdict(list)
                for item in items: partitions[str(item['prediction'].get(key,'UNKNOWN'))].append(item)
                groupings[name]={k:_metrics(v) for k,v in sorted(partitions.items())}
            cohorts.append({'source':source, 'classification':classification,
                            'evidence_category':'SYNTHETIC_TEST_ONLY' if classification=='SYNTHETIC_REPLAY' else 'UNVERIFIED_HISTORICAL',
                            'overall':_metrics(items), 'breakdowns':groupings})
    return {'counts': counts, 'reported_records':len(rows), 'truncated':truncated, 'cohorts':cohorts,
            'methodology':'Side-relative probability and direction; exit close versus recorded entry close. Descriptive only; no OOS or source identity verification.',
            'note':'Below 30 resolved forecasts metrics are withheld; 30 is a display rule, not a sufficiency guarantee. Disputed and manual-review outcomes are excluded. Counts other than total are partial when truncated.'}
