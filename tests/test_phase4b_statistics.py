"""Statistical primitives: synthetic inputs, no independent skill claim."""
import unittest
from nexus_ai.stat_validation import cscv_pbo, deflated_sharpe, block_bootstrap_mean, adjust_pvalues

class StatisticalValidationTests(unittest.TestCase):
    def test_cscv_enumerates_complementary_folds_and_ranks(self):
        a=[.01,.03,.01,.03,-.01,-.03,-.01,-.03]
        b=[-x for x in a]
        result=cscv_pbo({'a':a,'b':b},n_blocks=4,dataset_id='SYNTHETIC-TRAIN')
        self.assertEqual(result['n_partitions'],6)
        self.assertEqual(result['dataset_role'],'DISCOVERY_DIAGNOSTIC_ONLY')
        self.assertTrue(0 <= result['pbo'] <= 1)
        for fold in result['partitions']:
            self.assertEqual(set(fold['train_blocks']) | set(fold['test_blocks']),set(range(4)))
            self.assertFalse(set(fold['train_blocks']) & set(fold['test_blocks']))
            self.assertTrue(0 < fold['oos_relative_rank'] < 1)
        self.assertEqual(result,cscv_pbo({'b':b,'a':a},n_blocks=4,dataset_id='SYNTHETIC-TRAIN'))
    def test_cscv_rejects_invalid_and_degenerate_inputs(self):
        with self.assertRaises(ValueError): cscv_pbo({'a':[1]*8,'b':[2]*8},n_blocks=4,dataset_id='x')
        with self.assertRaises(ValueError): cscv_pbo({'a':[1]*8,'b':[1]*7},n_blocks=4,dataset_id='x')
        with self.assertRaises(ValueError): cscv_pbo({'a':[1]*8,'b':[1]*8},n_blocks=3,dataset_id='x')
    def test_deflation_increases_threshold_for_more_trials(self):
        returns=[0.02 if i%3 else -0.015 for i in range(120)]
        one=deflated_sharpe(returns,effective_trials=1,trial_sharpe_std=0,dataset_id='SYNTHETIC')
        many=deflated_sharpe(returns,effective_trials=100,trial_sharpe_std=.2,dataset_id='SYNTHETIC')
        self.assertGreater(many['expected_max_sharpe'],one['expected_max_sharpe'])
        self.assertLess(many['deflated_sharpe_probability'],one['deflated_sharpe_probability'])
        with self.assertRaises(ValueError): deflated_sharpe([1]*40,effective_trials=1,trial_sharpe_std=0,dataset_id='x')
        with self.assertRaises(ValueError): deflated_sharpe(returns,effective_trials=10,trial_sharpe_std=0,dataset_id='x')
    def test_bootstrap_is_seeded_and_documents_assumptions(self):
        values=[float(i%5) for i in range(50)]
        a=block_bootstrap_mean(values,dataset_id='SYNTHETIC',block_size=4,samples=200,seed=42)
        b=block_bootstrap_mean(values,dataset_id='SYNTHETIC',block_size=4,samples=200,seed=42)
        self.assertEqual(a,b)
        self.assertLessEqual(a['interval'][0],a['mean'])
        self.assertGreaterEqual(a['interval'][1],a['mean'])
        with self.assertRaises(ValueError): block_bootstrap_mean(values,dataset_id='',block_size=4)
    def test_multiple_testing_known_values(self):
        p={'a':.01,'b':.04,'c':.03}
        holm=adjust_pvalues(p,method='holm')['adjusted_pvalues']
        bh=adjust_pvalues(p,method='bh')['adjusted_pvalues']
        self.assertAlmostEqual(holm['a'],.03); self.assertAlmostEqual(holm['b'],.06); self.assertAlmostEqual(holm['c'],.06)
        self.assertAlmostEqual(bh['a'],.03); self.assertAlmostEqual(bh['b'],.04); self.assertAlmostEqual(bh['c'],.04)
        with self.assertRaises(ValueError): adjust_pvalues({'x':float('nan')})

if __name__ == '__main__': unittest.main()
