"""Execute local Phase 4B checks; external independence is never self-certified.

A local manifest is integrity-checkable but unsigned and forgeable by its owner.
It cannot prove an external provider, authenticated UTC or an independent host.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / 'phase4b_acceptance.json'
TIMEOUT = 600
SEMGREP_VERSION = '1.141.0'
# Provisioned by the hash-locked CI installation, not selected by an input or
# environment variable. The checkout and this virtualenv must be trusted.
SEMGREP_BIN = ROOT / '.venv' / 'semgrep' / 'bin' / 'semgrep'
SEMGREP_RULES_SHA256 = '54b0830f8a2ce5e34d2412258baa0a4c0ae68b3e2e3bb38e5e3dd35333ce7ae3'
SEMGREP_CONFIGS = ('python/lang/security', 'python/requests/security', 'javascript/browser/security')


def git(*args):
    if args not in (('rev-parse', 'HEAD'), ('status', '--porcelain', '--untracked-files=normal'), ('ls-files', '-z')):
        raise ValueError('unsupported git operation')
    # Never resolve git through a caller-controlled PATH. Remove Git environment
    # overrides and external fsmonitor helpers when binding the report to HEAD.
    executable = '/usr/bin/git'
    if not os.path.isfile(executable):
        raise ValueError('trusted git executable unavailable')
    env = {k: v for k, v in os.environ.items() if not k.startswith(('GIT_', 'LD_', 'DYLD_'))}
    env.update({'PATH': '/usr/bin:/bin', 'GIT_CONFIG_NOSYSTEM': '1',
                'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_TERMINAL_PROMPT': '0'})
    command = [executable, '-c', 'core.fsmonitor=false', '-c', 'core.untrackedCache=false', *args]
    return subprocess.check_output(command, cwd=ROOT, env=env, text=True, stderr=subprocess.DEVNULL).strip()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def rules_digest(root):
    """Bind selected scanner rules to reviewed, pinned file contents."""
    root = Path(root)
    if not root.is_absolute() or not root.is_dir():
        raise ValueError('absolute Semgrep rules directory required')
    h = hashlib.sha256()
    count = 0
    for folder in SEMGREP_CONFIGS:
        directory = root / folder
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError('Semgrep rule directory missing or linked')
        for p in sorted(directory.rglob('*')):
            if p.is_symlink():
                raise ValueError('linked Semgrep rules are not allowed')
            if p.is_file():
                name = p.relative_to(root).as_posix().encode()
                count += 1
                if count > 1000 or p.stat().st_size > 2 * 1024 * 1024:
                    raise ValueError('Semgrep rules exceed bounds')
                with p.open('rb') as stream:
                    data = stream.read(2 * 1024 * 1024 + 1)
                if len(data) > 2 * 1024 * 1024:
                    raise ValueError('Semgrep rules exceed bounds')
                h.update(len(name).to_bytes(4, 'big')); h.update(name)
                h.update(len(data).to_bytes(8, 'big')); h.update(data)
    if not count:
        raise ValueError('no Semgrep rules')
    return h.hexdigest()


def run_command(operation, target, *, bandit_report=None, semgrep_report=None, semgrep_rules=None):
    # No user-selected executable or shell fragments. Output paths are passed
    # as single arguments to a fixed local tool, never interpreted by a shell.
    if operation == 'tests':
        command = [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v']
    elif operation == 'bandit' and bandit_report is not None:
        command = [sys.executable, '-m', 'bandit', '-r', 'nexus_ai', 'scripts', '-f', 'json', '-o', str(bandit_report), '-q']
    elif operation == 'semgrep' and semgrep_report is not None and semgrep_rules is not None:
        binary = SEMGREP_BIN
        if any(p.is_symlink() for p in (ROOT / '.venv', ROOT / '.venv' / 'semgrep', binary.parent, binary)) or not binary.is_file():
            raise ValueError('trusted Semgrep installation unavailable or linked')
        if rules_digest(semgrep_rules) != SEMGREP_RULES_SHA256:
            raise ValueError('Semgrep rules digest mismatch')
        command = [str(binary), 'scan', '--error', '--metrics=off', '--disable-version-check']
        for config in SEMGREP_CONFIGS:
            command.extend(['--config', str(Path(semgrep_rules) / config)])
        command += ['--json', '--output', str(semgrep_report), 'nexus_ai', 'scripts', 'static']
    else:
        raise ValueError('unsupported verification operation')
    start = datetime.now(timezone.utc).isoformat()
    tick = time.monotonic()
    # Prevent inherited Python import-path and loader injection from silently
    # changing the checked tools. NODE_PATH and the browser path remain
    # explicit environment dependencies for browser integration tests.
    env = {k: v for k, v in os.environ.items()
           if k not in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP', 'PYTHONINSPECT', 'LD_PRELOAD', 'DYLD_INSERT_LIBRARIES')
           and not (operation == 'semgrep' and k.startswith(('SEMGREP_', 'GIT_', 'LD_', 'DYLD_')))}
    if operation == 'semgrep':
        env.update({'PATH': str(binary.parent) + ':/usr/bin:/bin', 'SEMGREP_SEND_METRICS':'off',
                    'SEMGREP_ENABLE_VERSION_CHECK':'0'})
    try:
        proc = subprocess.run(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=TIMEOUT, check=False)
        target.write_bytes(proc.stdout)
        return {'command': command, 'exit_code': proc.returncode, 'started_local_utc': start,
                'elapsed_monotonic_seconds': round(time.monotonic()-tick, 3), 'error': None}
    except (OSError, subprocess.TimeoutExpired) as exc:
        target.write_text('command did not complete: ' + type(exc).__name__ + '\n')
        return {'command': command, 'exit_code': None, 'started_local_utc': start,
                'elapsed_monotonic_seconds': round(time.monotonic()-tick, 3), 'error': type(exc).__name__}


def test_status(command_result, content):
    if command_result['exit_code'] is None:
        return 'NOT RUN', 'suite did not complete'
    if command_result['exit_code'] != 0:
        return 'FAIL', 'regression command failed'
    if not re.search(r'^Ran [1-9][0-9]* tests? in ', content, flags=re.MULTILINE):
        return 'FAIL', 'missing unittest summary'
    if re.search(r'\bskipped\b', content, flags=re.IGNORECASE):
        return 'FAIL', 'at least one test was skipped'
    marker = re.search(r'^Real Chromium local result: (\{.*\})$', content, flags=re.MULTILINE)
    try:
        browser = json.loads(marker.group(1)) if marker else {}
    except (ValueError, TypeError):
        browser = {}
    if (browser.get('tests') != 'PASS' or browser.get('sandbox_enabled') is not True
        or browser.get('web_security_disabled') is not False or browser.get('page_errors') != 0
        or browser.get('unexpected_console_errors') != 0):
        return 'FAIL', 'required sandboxed browser evidence missing or failed'
    if not re.search(r'^test_real_engine_process_abrupt_restart_and_idempotency .* \.\.\. ok$', content, re.MULTILINE):
        return 'FAIL', 'process restart test did not run successfully'
    return 'PASS', 'full local suite, browser and process restart passed; not independent acceptance'


def scan_status(command_result, path):
    if command_result['exit_code'] is None:
        return 'NOT RUN', 'Bandit did not complete'
    try:
        report = json.loads(path.read_text())
        findings, errors = report['results'], report['errors']
        if not isinstance(findings, list) or not isinstance(errors, list):
            raise ValueError('invalid scanner schema')
        if command_result['exit_code'] not in (0, 1) or errors:
            return 'FAIL', 'scanner returned an error'
        if any(item['issue_severity'] not in ('LOW', 'MEDIUM', 'HIGH') for item in findings):
            return 'FAIL', 'unrecognized severity'
        if any(item['issue_severity'] in ('MEDIUM', 'HIGH') for item in findings):
            return 'FAIL', 'medium/high findings require remediation or independent adjudication'
        if bool(findings) != (command_result['exit_code'] == 1):
            return 'FAIL', 'scanner exit code and findings disagree'
        return 'INDEPENDENT VERIFICATION REQUIRED', f'{len(findings)} LOW findings; independent security assessment required'
    except (ValueError, KeyError, TypeError, OSError):
        return 'NOT RUN', 'Bandit JSON missing or invalid'


def semgrep_status(command_result, path, expected_targets):
    if command_result['exit_code'] is None:
        return 'NOT RUN', 'Semgrep did not complete'
    try:
        report = json.loads(path.read_text())
        findings, errors = report['results'], report['errors']
        scanned = report['paths']['scanned']
        if (report['version'] != SEMGREP_VERSION or not isinstance(findings, list)
                or not isinstance(errors, list) or not isinstance(scanned, list)
                or report.get('skipped_rules') != [] or errors):
            return 'FAIL', 'Semgrep version, schema, errors or skipped rules invalid'
        if (not expected_targets or not set(expected_targets).issubset(set(scanned))
                or command_result['exit_code'] not in (0, 1)):
            return 'FAIL', 'Semgrep target coverage or exit code invalid'
        if any(not isinstance(item, dict) or not isinstance(item.get('extra'), dict)
               or item['extra'].get('severity') not in ('INFO','WARNING','ERROR') for item in findings):
            return 'FAIL', 'Semgrep finding severity invalid'
        if bool(findings) != (command_result['exit_code'] == 1):
            return 'FAIL', 'Semgrep exit code and findings disagree'
        if findings:
            return 'FAIL', f'{len(findings)} Semgrep findings require resolution or independent disposition'
        return 'PASS', 'pinned Semgrep rules, version and target coverage verified locally'
    except (ValueError, KeyError, TypeError, OSError):
        return 'NOT RUN', 'Semgrep JSON missing or invalid'


def combined_scan_status(bandit, semgrep):
    if bandit[0] in ('FAIL', 'NOT RUN') or semgrep[0] in ('FAIL', 'NOT RUN'):
        return 'FAIL', f'Bandit: {bandit[1]}; Semgrep: {semgrep[1]}'
    return 'INDEPENDENT VERIFICATION REQUIRED', f'Bandit: {bandit[1]}; Semgrep: {semgrep[1]}'


def make_report(contract, test_result, scan_result, commit, artifact_hashes):
    outcomes = {
        'regression_browser_restart': test_result,
        'security_scan': scan_result,
        'independent_security_review': ('INDEPENDENT VERIFICATION REQUIRED', 'no reviewer evidence is automatically accepted'),
        'provider_observations': ('INDEPENDENT VERIFICATION REQUIRED', 'no local fixture or self-declared source establishes genuine provider origin'),
        'trusted_time': ('INDEPENDENT VERIFICATION REQUIRED', 'no local wall clock or Date header establishes trusted time'),
        'off_host_recovery': ('INDEPENDENT VERIFICATION REQUIRED', 'local process and filesystem cannot establish independent off-host recovery'),
        'risk_kill_switch': ('INDEPENDENT VERIFICATION REQUIRED', 'local tests require independent control review'),
        'cross_system': ('INDEPENDENT VERIFICATION REQUIRED', 'external acquisition, time and recovery integration not independently accepted'),
        'evidence_integrity': ('INDEPENDENT VERIFICATION REQUIRED', 'unsigned local hashes do not attest independent origin'),
    }
    requirements = contract.get('requirements')
    if contract.get('schema') != 'dy-phase4b-contract@1' or not isinstance(requirements, list):
        raise ValueError('invalid acceptance contract')
    ids = [item.get('id') for item in requirements if isinstance(item, dict)]
    if len(ids) != len(requirements) or len(set(ids)) != len(ids) or set(ids) != set(outcomes):
        raise ValueError('missing, duplicate or unsupported requirement')
    required_fields = {'acceptance_condition', 'implementation', 'missing_implementation', 'evidence',
                       'verification_method', 'environment', 'evidence_location', 'remaining_dependencies'}
    if any(not all(isinstance(item.get(field), str) and item[field] for field in required_fields)
           for item in requirements):
        raise ValueError('incomplete acceptance requirement')
    rows = []
    for requirement in requirements:
        status, reason = outcomes[requirement['id']]
        rows.append({**requirement, 'status': status, 'determination': reason})
    return {'schema': 'dy-phase4b-acceptance@1', 'commit_sha': commit,
            'scope': 'LOCAL_UNATTESTED', 'artifacts_sha256': artifact_hashes,
            'requirements': rows, 'phase4b_complete': bool(rows) and all(row['status'] == 'PASS' for row in rows),
            'note': 'External claims are deliberately not certified from self-reported files or local hashes.'}


def inspect_attestation(args, commit):
    """Signature intake only. The local clock and policy are not independently attested."""
    import sqlite3
    sys.path.insert(0, str(ROOT))
    from nexus_ai.attestations import parse_json, verify_envelope
    from nexus_ai.staging_security import _private_file

    envelope, policy, evidence, replay = map(Path, (args.attestation, args.attestation_policy,
                                                     args.attestation_evidence, args.attestation_replay_db))
    for path in (envelope, policy, evidence):
        _private_file(path, must_exist=True)
    _private_file(replay, must_exist=False)
    # The containing directory is private; refuse a symlink even if it appears
    # between validation and opening. This does not defend against its owner.
    fd = os.open(replay, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    _private_file(replay, must_exist=True)
    with envelope.open('rb') as stream:
        raw = stream.read(65537)
    with policy.open('rb') as stream:
        trusted_policy = parse_json(stream.read(65537))
    with sqlite3.connect(replay, timeout=10) as db:
        result = verify_envelope(raw, policy=trusted_policy, expected_commit=commit,
                                 expected_nonce=args.attestation_nonce, evidence_sha256=sha(evidence),
                                 observed_time=datetime.now(timezone.utc), replay_db=db)
    result['clock'] = 'LOCAL_UNTRUSTED; expiration is provisional'
    return result


def collect(output, attestation_args=None):
    output = Path(output).absolute()
    commit = git('rev-parse', 'HEAD')
    if git('status', '--porcelain', '--untracked-files=normal'):
        raise ValueError('clean checkout required before evidence collection')
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    run_id = uuid.uuid4().hex
    unittest_file = output / 'unittest.log'
    test = run_command('tests', unittest_file)
    bandit_file = output / 'bandit.json'
    bandit = run_command('bandit', output / 'bandit.log', bandit_report=bandit_file)
    semgrep_file = output / 'semgrep.json'
    semgrep_log = output / 'semgrep.log'
    rule_root = os.environ.get('DY_SEMGREP_RULES')
    try:
        semgrep = run_command('semgrep', semgrep_log, semgrep_report=semgrep_file,
                              semgrep_rules=rule_root)
        if rules_digest(rule_root) != SEMGREP_RULES_SHA256:
            raise ValueError('Semgrep rules changed during scan')
    except (OSError, ValueError) as exc:
        semgrep_log.write_text('Semgrep unavailable or rules invalid: ' + type(exc).__name__ + '\n')
        semgrep = {'command': [], 'exit_code': None, 'error': type(exc).__name__}
    if git('rev-parse', 'HEAD') != commit or git('status', '--porcelain', '--untracked-files=normal'):
        raise ValueError('checkout changed during collection; evidence rejected')
    artifacts = {p.name: sha(p) for p in (unittest_file, output / 'bandit.log', semgrep_log)}
    for path in (bandit_file, semgrep_file):
        if path.is_file(): artifacts[path.name] = sha(path)
    contract = json.loads(CONTRACT.read_text())
    artifacts['phase4b_acceptance.json'] = sha(CONTRACT)
    targets = [name for name in git('ls-files', '-z').split('\x00')
               if (name.startswith(('nexus_ai/', 'scripts/')) and name.endswith('.py'))
               or (name.startswith('static/') and name.endswith('.js'))]
    security = combined_scan_status(scan_status(bandit, bandit_file),
                                    semgrep_status(semgrep, semgrep_file, targets))
    report = make_report(contract, test_status(test, unittest_file.read_text(errors='replace')),
                         security, commit, artifacts)
    if attestation_args is not None:
        report['attestation_intake'] = inspect_attestation(attestation_args, commit)
    report['run'] = {'id': run_id, 'generated_local_utc': datetime.now(timezone.utc).isoformat(),
                     'platform': platform.platform(), 'python': platform.python_version(),
                     'tests': test, 'bandit': bandit, 'semgrep': semgrep}
    (output / 'acceptance.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, help='new output directory; use ignored verification-runs/ locally')
    parser.add_argument('--attestation', help='private signed envelope (diagnostic intake only)')
    parser.add_argument('--attestation-policy', help='separately pinned private signer policy')
    parser.add_argument('--attestation-evidence', help='private underlying evidence file')
    parser.add_argument('--attestation-nonce', help='fresh externally issued 32-byte nonce as lowercase hex')
    parser.add_argument('--attestation-replay-db', help='persistent private replay database')
    args = parser.parse_args()
    values = (args.attestation, args.attestation_policy, args.attestation_evidence,
              args.attestation_nonce, args.attestation_replay_db)
    if any(values) and not all(values):
        parser.error('all attestation arguments are required together')
    try:
        report = collect(args.output, args if all(values) else None)
    except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(json.dumps({'phase4b_complete': False, 'status': 'FAIL', 'error': str(exc)}))
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report['phase4b_complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
