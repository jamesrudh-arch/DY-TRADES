"""Predeclared chronological split plans, not training or OOS verification."""
from datetime import timedelta
from .history_store import _utc


def walk_forward_plan(events, windows, *, embargo: timedelta, dataset_id: str) -> dict:
    """Purge training labels that overlap each test window's pre-test embargo.

    Each event has unique id, feature_time and label_end aware timestamps.
    Test windows are ordered non-overlapping [start,end) feature-time ranges.
    Embargo is before each test window; no future events enter training.
    The caller must establish true timestamp/label availability and dataset
    independence; this function cannot verify model fitting or its provenance.
    """
    if not isinstance(dataset_id, str) or not dataset_id or not isinstance(embargo, timedelta) or embargo < timedelta(0):
        raise ValueError('dataset id and non-negative embargo required')
    if not events or not windows:
        raise ValueError('events and test windows required')
    parsed=[]; ids=set()
    for event in events:
        ident=event['id']; t=_utc(event['feature_time']); end=_utc(event['label_end'])
        if not isinstance(ident,str) or not ident or ident in ids or end < t:
            raise ValueError('unique IDs and valid label intervals required')
        ids.add(ident); parsed.append((ident,t,end))
    if any(a[1] > b[1] for a,b in zip(parsed,parsed[1:])):
        raise ValueError('events must be chronologically ordered')
    folds=[]; previous_end=None
    for start,end in windows:
        start,end=_utc(start),_utc(end)
        if end<=start or (previous_end is not None and start<previous_end):
            raise ValueError('windows must be ordered, non-overlapping and nonempty')
        limit=start-embargo
        train=[i for i,t,label_end in parsed if t<limit and label_end<=limit]
        test=[i for i,t,_ in parsed if start<=t<end]
        purged=[i for i,t,label_end in parsed if t<start and not (t<limit and label_end<=limit)]
        if not train or not test:
            raise ValueError('each fold requires non-empty train and test samples')
        folds.append({'test_start':start.isoformat(),'test_end':end.isoformat(),
                      'training_ids':train,'test_ids':test,'purged_ids':purged})
        previous_end=end
    return {'dataset_id':dataset_id,'embargo_seconds':embargo.total_seconds(), 'folds':folds,
            'status':'PLAN_ONLY_NOT_INDEPENDENT_EVALUATION',
            'note':'Pre-test embargo and label-end purging do not prove independent data, unbiased selection, adequate sample size, or model performance.'}
