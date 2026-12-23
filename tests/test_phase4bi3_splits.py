"""Synthetic split planning tests, not evidence of market skill."""
import unittest
from datetime import datetime,timedelta,timezone
from nexus_ai.validation_splits import walk_forward_plan

T=datetime(2025,1,1,tzinfo=timezone.utc)
def e(i,horizon=1): return {'id':str(i),'feature_time':T+timedelta(hours=i),'label_end':T+timedelta(hours=i+horizon)}

class SplitTests(unittest.TestCase):
    def test_purge_embargo_and_chronology(self):
        events=[e(0),e(1,3),e(2),e(3),e(4),e(5),e(6)]
        plan=walk_forward_plan(events,[(T+timedelta(hours=4),T+timedelta(hours=6))],embargo=timedelta(hours=1),dataset_id='synthetic')
        fold=plan['folds'][0]
        self.assertEqual(fold['training_ids'],['0','2'])
        self.assertEqual(fold['purged_ids'],['1','3'])
        self.assertEqual(fold['test_ids'],['4','5'])
        self.assertEqual(plan['status'],'PLAN_ONLY_NOT_INDEPENDENT_EVALUATION')
    def test_reject_overlapping_windows_and_duplicate_ids(self):
        events=[e(i) for i in range(10)]
        with self.assertRaises(ValueError): walk_forward_plan(events,[(T+timedelta(hours=4),T+timedelta(hours=7)),(T+timedelta(hours=6),T+timedelta(hours=8))],embargo=timedelta(0),dataset_id='x')
        with self.assertRaises(ValueError): walk_forward_plan(events+[events[0]],[(T+timedelta(hours=4),T+timedelta(hours=7))],embargo=timedelta(0),dataset_id='x')

if __name__=='__main__': unittest.main()
