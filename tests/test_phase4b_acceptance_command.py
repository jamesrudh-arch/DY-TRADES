"""Acceptance evaluator tests; generated samples are fixtures, not independent evidence."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.phase4b_acceptance import CONTRACT, git, make_report, run_command, scan_status, test_status

BROWSER='Real Chromium local result: {"tests":"PASS","sandbox_enabled":true,"web_security_disabled":false,"page_errors":0,"unexpected_console_errors":0}'
RESTART='test_real_engine_process_abrupt_restart_and_idempotency (test_paper_journal.JournalTests.test_real_engine_process_abrupt_restart_and_idempotency) ... ok'
LOG='Ran 241 tests in 1.0s\n\nOK\n'+BROWSER+'\n'+RESTART+'\n'

class AcceptanceCommandTests(unittest.TestCase):
    def test_external_operation_selection_cannot_execute_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)/'result'
            with self.assertRaises(ValueError):run_command('sh -c echo unsafe',target)
            with self.assertRaises(ValueError):run_command('bandit',target)
            with self.assertRaises(ValueError):git('config','--list')
            self.assertFalse(target.exists())

    def test_git_ignores_untrusted_path_and_git_overrides(self):
        expected=git('rev-parse','HEAD')
        with tempfile.TemporaryDirectory() as directory:
            fake=Path(directory)/'git'
            fake.write_text('#!/bin/sh\necho not-the-real-commit\n');fake.chmod(0o700)
            with patch.dict(os.environ, {'PATH':directory, 'GIT_DIR':directory, 'GIT_CONFIG_GLOBAL':str(fake)}):
                self.assertEqual(git('rev-parse','HEAD'),expected)

    def test_child_command_strips_python_and_loader_injection(self):
        class Result:
            stdout=b'passed'
            returncode=0
        with tempfile.TemporaryDirectory() as directory, patch('scripts.phase4b_acceptance.subprocess.run',return_value=Result()) as run:
            with patch.dict(os.environ, {'PYTHONPATH':'unsafe', 'PYTHONHOME':'unsafe', 'LD_PRELOAD':'unsafe'}):
                result=run_command('tests',Path(directory)/'out')
            self.assertEqual(result['exit_code'],0)
            for key in ('PYTHONPATH','PYTHONHOME','LD_PRELOAD'):
                self.assertNotIn(key,run.call_args.kwargs['env'])
            self.assertNotIn('shell',run.call_args.kwargs)

    def test_suite_needs_real_browser_restart_and_no_skips(self):
        self.assertEqual(test_status({'exit_code':0},LOG)[0],'PASS')
        for text in (LOG.replace(BROWSER,''), LOG.replace(RESTART,''), LOG+'skipped=1\n', LOG.replace('"sandbox_enabled":true','"sandbox_enabled":false'), 'OK'):
            with self.subTest(text=text):self.assertEqual(test_status({'exit_code':0},text)[0],'FAIL')
        self.assertEqual(test_status({'exit_code':1},LOG)[0],'FAIL')
        self.assertEqual(test_status({'exit_code':None},LOG)[0],'NOT RUN')

    def test_bandit_and_external_attestation_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'bandit.json'
            def write(results,errors=[]):path.write_text(json.dumps({'results':results,'errors':errors}))
            write([{'issue_severity':'LOW'}])
            self.assertEqual(scan_status({'exit_code':1},path)[0],'INDEPENDENT VERIFICATION REQUIRED')
            write([{'issue_severity':'HIGH'}])
            self.assertEqual(scan_status({'exit_code':1},path)[0],'FAIL')
            write([],['scanner error'])
            self.assertEqual(scan_status({'exit_code':0},path)[0],'FAIL')
            write([])
            self.assertEqual(scan_status({'exit_code':1},path)[0],'FAIL')
            path.write_text('not json')
            self.assertEqual(scan_status({'exit_code':1},path)[0],'NOT RUN')

    def test_contract_cannot_drop_or_duplicate_requirements(self):
        contract=json.loads(CONTRACT.read_text())
        report=make_report(contract,('PASS','fixtures'),('INDEPENDENT VERIFICATION REQUIRED','fixtures'),'a'*40,{})
        self.assertFalse(report['phase4b_complete'])
        self.assertEqual(next(x for x in report['requirements'] if x['id']=='provider_observations')['status'],'INDEPENDENT VERIFICATION REQUIRED')
        for invalid in (contract['requirements'][:-1],contract['requirements']+[contract['requirements'][0]]):
            with self.assertRaises(ValueError):make_report({**contract,'requirements':invalid},('PASS',''),('PASS',''),'a'*40,{})

if __name__=='__main__': unittest.main()
