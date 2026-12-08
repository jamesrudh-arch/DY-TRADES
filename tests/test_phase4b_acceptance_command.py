"""Acceptance evaluator tests; generated samples are fixtures, not independent evidence."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.phase4b_acceptance import (CONTRACT, SEMGREP_CONFIGS, combined_scan_status, git, make_report,
                                        rules_digest, run_command, scan_status, semgrep_status, test_status)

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
            hostile = {'PYTHONPATH':'unsafe', 'PYTHONHOME':'unsafe', 'LD_PRELOAD':'unsafe',
                       'LD_AUDIT':'unsafe', 'LD_LIBRARY_PATH':'unsafe', 'GIT_DIR':'unsafe',
                       'NODE_OPTIONS':'unsafe', 'BASH_ENV':'unsafe', 'DY_TEST_CHROMIUM':'unsafe',
                       'NODE_PATH':'unsafe', 'PATH':'unsafe', 'HOME':'unsafe'}
            with patch.dict(os.environ, hostile):
                result=run_command('tests',Path(directory)/'out')
            self.assertEqual(result['exit_code'],0)
            env=run.call_args.kwargs['env']
            for key in ('PYTHONPATH','PYTHONHOME','LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH','GIT_DIR','NODE_OPTIONS','BASH_ENV'):
                self.assertNotIn(key,env)
            for key in ('DY_TEST_CHROMIUM','NODE_PATH','PATH','HOME'):
                self.assertNotEqual(env[key],'unsafe')
            self.assertNotIn('shell',run.call_args.kwargs)

    def test_real_loader_and_import_injection_cannot_forge_bandit(self):
        # Linux CI supplies a C compiler. Exercise the actual dynamic loader,
        # not just a mocked environment. The parent is already running before
        # the hostile variables are set, so this tests the child boundary.
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); marker=root/'loader-ran'; forged=root/'forged'
            source=root/'audit.c'; library=root/'audit.so'
            source.write_text('#include <link.h>\n#include <fcntl.h>\n#include <unistd.h>\n'
                              '__attribute__((constructor)) static void init(void) {'
                              'int f=open('+json.dumps(str(marker))+',O_CREAT|O_WRONLY,0600);'
                              'if(f>=0)close(f);}\nunsigned int la_version(unsigned int v){return v;}\n')
            subprocess.run(['/usr/bin/cc','-shared','-fPIC','-o',str(library),str(source)],check=True)
            (root/'bandit.py').write_text('from pathlib import Path\nPath('+repr(str(forged))+').write_text("forged")\n')
            fake=root/'python';fake.write_text('#!/bin/sh\ntouch '+str(forged)+'\n');fake.chmod(0o700)
            hostile={'LD_AUDIT':str(library),'LD_PRELOAD':str(library), 'LD_LIBRARY_PATH':str(root),
                     'PYTHONPATH':str(root),'PYTHONHOME':str(root), 'PYTHONUSERBASE':str(root),
                     'PATH':str(root),'BASH_ENV':str(fake),'ENV':str(fake), 'GLIBC_TUNABLES':'bad',
                     'BANDIT_CONFIG_FILE':str(root/'fake'), 'HOME':str(root)}
            with patch('scripts.phase4b_acceptance.CHECK_PYTHON',Path(sys.executable)), patch.dict(os.environ,hostile):
                result=run_command('bandit',root/'log',bandit_report=root/'report.json')
                git('rev-parse','HEAD')
            self.assertIsNotNone(result['exit_code'])
            self.assertFalse(marker.exists(),'dynamic-loader injection executed')
            self.assertFalse(forged.exists(),'environment-selected executable or module executed')
            if (root/'report.json').exists():
                report=json.loads((root/'report.json').read_text())
                self.assertIn('results',report)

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

    def test_semgrep_ignores_untrusted_binary_and_loader_environment(self):
        class Result:
            stdout=b''
            returncode=1
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); binary=root/'.venv'/'semgrep'/'bin'/'python'
            binary.parent.mkdir(parents=True);binary.write_text('trusted fixture');binary.chmod(0o700)
            fake=root/'semgrep';fake.write_text('attacker fixture');fake.chmod(0o700)
            rules=root/'rules';rules.mkdir()
            with patch('scripts.phase4b_acceptance.ROOT',root), \
                 patch('scripts.phase4b_acceptance.SEMGREP_PYTHON',binary), \
                 patch('scripts.phase4b_acceptance.os.path.samefile',return_value=True) as samefile, \
                 patch('scripts.phase4b_acceptance.rules_digest',return_value='54b0830f8a2ce5e34d2412258baa0a4c0ae68b3e2e3bb38e5e3dd35333ce7ae3'), \
                 patch('scripts.phase4b_acceptance.subprocess.run',return_value=Result()) as run, \
                 patch.dict(os.environ,{'DY_SEMGREP_BIN':str(fake),'LD_LIBRARY_PATH':'unsafe','GIT_DIR':'unsafe'}):
                run_command('semgrep',root/'log',semgrep_report=root/'result.json',semgrep_rules=rules)
                self.assertEqual(run.call_args.args[0][0],str(binary))
                self.assertIn('-I',run.call_args.args[0])
                for key in ('LD_LIBRARY_PATH','GIT_DIR'):
                    self.assertNotIn(key,run.call_args.kwargs['env'])
                samefile.return_value=False
                with self.assertRaises(ValueError):
                    run_command('semgrep',root/'log',semgrep_report=root/'result.json',semgrep_rules=rules)
                samefile.return_value=True
                binary.unlink();binary.parent.rmdir();binary.parent.symlink_to(root, target_is_directory=True)
                with self.assertRaises(ValueError):
                    run_command('semgrep',root/'log',semgrep_report=root/'result.json',semgrep_rules=rules)

    def test_semgrep_findings_missing_targets_or_errors_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'semgrep.json'
            clean={'version':'1.141.0','results':[],'errors':[], 'paths':{'scanned':['nexus_ai/a.py']},'skipped_rules':[]}
            def check(report,code=0,targets=('nexus_ai/a.py',)):
                path.write_text(json.dumps(report))
                return semgrep_status({'exit_code':code},path,targets)[0]
            self.assertEqual(check(clean),'PASS')
            finding={'extra':{'severity':'ERROR'}}
            self.assertEqual(check({**clean,'results':[finding]},1),'FAIL')
            self.assertEqual(check({**clean,'results':[finding]},0),'FAIL')
            self.assertEqual(check({**clean,'errors':[{}]}),'FAIL')
            self.assertEqual(check({**clean,'skipped_rules':['missing']}),'FAIL')
            self.assertEqual(check({**clean,'version':'other'}),'FAIL')
            self.assertEqual(check({**clean,'paths':{'scanned':[]}}),'FAIL')
            self.assertEqual(check(clean,2),'FAIL')
            self.assertEqual(semgrep_status({'exit_code':None},path,('nexus_ai/a.py',))[0],'NOT RUN')
            self.assertEqual(combined_scan_status(('INDEPENDENT VERIFICATION REQUIRED','low'),('FAIL','finding'))[0],'FAIL')

    def test_rules_are_pinned_and_tampering_or_symlinks_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in SEMGREP_CONFIGS:
                d=root/name;d.mkdir(parents=True);(d/'rule.yml').write_text('fixture')
            before=rules_digest(root)
            (root/SEMGREP_CONFIGS[0]/'rule.yml').write_text('modified')
            self.assertNotEqual(rules_digest(root),before)
            (root/SEMGREP_CONFIGS[0]/'link').symlink_to(root/SEMGREP_CONFIGS[1]/'rule.yml')
            with self.assertRaises(ValueError):rules_digest(root)
            with self.assertRaises(ValueError):run_command('semgrep',root/'log')

    def test_contract_cannot_drop_or_duplicate_requirements(self):
        contract=json.loads(CONTRACT.read_text())
        report=make_report(contract,('PASS','fixtures'),('INDEPENDENT VERIFICATION REQUIRED','fixtures'),'a'*40,{})
        self.assertFalse(report['phase4b_complete'])
        self.assertEqual(next(x for x in report['requirements'] if x['id']=='provider_observations')['status'],'INDEPENDENT VERIFICATION REQUIRED')
        for invalid in (contract['requirements'][:-1],contract['requirements']+[contract['requirements'][0]]):
            with self.assertRaises(ValueError):make_report({**contract,'requirements':invalid},('PASS',''),('PASS',''),'a'*40,{})

    def _external_checks(self, **overrides):
        checks={'reviewer':('PASS','reviewed'),'provider':('PASS','observed'),'rights':('PASS','authorized'),
                'time':('PASS','authenticated'),'recovery':('PASS','restored'),'storage':('PASS','encrypted'),
                'anchor':('PASS','anchored')}
        checks.update(overrides)
        return [{'category':cat,'verdict':v[0],'reason':v[1]} for cat,v in checks.items()]

    def test_external_accept_passes_external_gates(self):
        contract=json.loads(CONTRACT.read_text())
        report=make_report(contract,('PASS','x'),('PASS','x'),'a'*40, {},
                           external_results={'verdict':'ACCEPT','checks':self._external_checks()})
        statuses={row['id']:row['status'] for row in report['requirements']}
        for gate in ('independent_security_review','provider_observations','trusted_time','off_host_recovery','evidence_integrity'):
            self.assertEqual(statuses[gate],'PASS', gate)
        # The local risk gate and cross-system chain are not certified by evidence categories alone.
        self.assertEqual(statuses['risk_kill_switch'],'INDEPENDENT VERIFICATION REQUIRED')
        self.assertEqual(statuses['cross_system'],'INDEPENDENT VERIFICATION REQUIRED')
        self.assertFalse(report['phase4b_complete'])

    def test_external_reject_fails_the_affected_gates(self):
        contract=json.loads(CONTRACT.read_text())
        report=make_report(contract,('PASS','x'),('PASS','x'),'a'*40, {},
                           external_results={'verdict':'REJECT','checks':self._external_checks(
                               provider=('REJECT','provider rejected: not fresh'))})
        statuses={row['id']:row['status'] for row in report['requirements']}
        row=next(r for r in report['requirements'] if r['id']=='provider_observations')
        self.assertEqual(statuses['provider_observations'],'FAIL')
        self.assertIn('provider', row['determination'])
        self.assertFalse(report['phase4b_complete'])

    def test_external_missing_category_fails_gate(self):
        contract=json.loads(CONTRACT.read_text())
        report=make_report(contract,('PASS','x'),('PASS','x'),'a'*40, {},
                           external_results={'verdict':'REJECT','checks':self._external_checks(time=('REQUIRED','missing'))})
        statuses={row['id']:row['status'] for row in report['requirements']}
        self.assertEqual(statuses['trusted_time'],'FAIL')
        self.assertFalse(report['phase4b_complete'])

if __name__=='__main__': unittest.main()
