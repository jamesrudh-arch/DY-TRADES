#!/usr/bin/env python3
"""Build a machine-readable durable evidence manifest.

Assembles a manifest.json for the evidence bundle produced by the
GitHub-hosted acceptance workflow, binding it to the exact source commit, the
workflow that ran, the environment, the dependency locks, and the artifact
hashes. No external inputs are trusted; everything is read from the checkout
and environment.

Contains every source and workflow SHA, toolchain identities and artifact
SHA-256s. Contains NO secrets: no passwords, session tokens, TOTP secrets,
connection strings, or production data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version as pkg_version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / '.github' / 'workflows' / 'phase4b-verification.yml'


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def git(*args) -> str:
    # Fixed, absolute executable path resolved at runtime — never a caller-
    # controlled argument or shell fragment.
    git_bin = shutil.which('git')
    if not git_bin:
        return 'unavailable'
    try:
        return subprocess.check_output(  # nosemgrep: dangerous-subprocess-use-audit — allowlisted git binary + fixed flags (no untrusted input)
            [git_bin, *args], cwd=ROOT, text=True,
            stderr=subprocess.DEVNULL).strip()
    except Exception:
        return 'unavailable'


def file_sha256(rel) -> str:
    p = ROOT / rel
    try:
        return sha256_file(p)
    except OSError:
        return 'missing'


def chromium_version(chrome_path: Path) -> str:
    if not chrome_path.is_file():
        return 'unavailable'
    try:
        result = subprocess.run(  # nosemgrep: dangerous-subprocess-use-audit
            [str(chrome_path), '--version'], capture_output=True, text=True, timeout=30)
        return (result.stdout or result.stderr or '').strip() or 'unavailable'
    except Exception:
        return 'unavailable'


def postgres_version():
    try:
        sys.path.insert(0, str(ROOT / 'tests'))
        import real_pg  # noqa: PLC0415

        bin_dir = real_pg._binary_dir()
        result = subprocess.run(  # nosemgrep: dangerous-subprocess-use-audit
            [str(bin_dir / 'postgres'), '--version'], capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            return 'unavailable'
        return result.stdout.strip()
    except Exception as exc:
        return f'unavailable ({type(exc).__name__})'


def node_version() -> str:
    node = shutil.which('node')
    if not node:
        return 'unavailable'
    try:
        result = subprocess.run(  # nosemgrep: dangerous-subprocess-use-audit
            [node, '--version'], capture_output=True, text=True, timeout=30)
        return result.stdout.strip() or 'unavailable'
    except Exception:
        return 'unavailable'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, help='manifest.json path')
    parser.add_argument('--evidence-dir', required=True, help='directory of evidence files to hash')
    parser.add_argument('--acceptance', required=True, help='raw acceptance.json path')
    parser.add_argument('--screenshot', action='append', default=[], help='screenshot artifact to hash (optional)')
    parser.add_argument('--junit', action='append', default=[], help='junit.xml artifact to hash (optional)')
    args = parser.parse_args()

    evidence_dir = Path(args.evidence_dir).resolve()
    screenshots = [Path(p).resolve() for p in args.screenshot]
    junit = [Path(p).resolve() for p in args.junit]
    screenshots = [p for p in screenshots]
    junit = [p for p in junit]

    acceptance = Path(args.acceptance).resolve()
    acceptance_status = 'unreadable'
    phase4b_complete = 'unreadable'
    regression_status = 'unreadable'
    security_scan_status = 'unreadable'
    tests_exit = None
    try:
        report = json.loads(acceptance.read_text()) if acceptance.is_file() else {}
        acceptance_status = report.get('schema') or 'unreadable'
        phase4b_complete = report.get('phase4b_complete')
        regression_status = next(
            (row.get('status') for row in report.get('requirements', []) if row.get('id') == 'regression_browser_restart'),
            'unreadable')
        security_scan_status = next(
            (row.get('status') for row in report.get('requirements', []) if row.get('id') == 'security_scan'),
            'unreadable')
        tests_exit = (report.get('run') or {}).get('tests', {}).get('exit_code')
    except Exception as exc:
        # Record, don't swallow silently: the manifest stays honest about the failure.
        acceptance_status = 'unreadable (' + type(exc).__name__ + ')'

    chrome = Path(os.environ.get('DY_TEST_CHROMIUM', ROOT / '.venv' / 'browser' / 'chromium'))
    locks = {
        'tests/ci/requirements.txt': file_sha256('tests/ci/requirements.txt'),
        'tests/ci/semgrep-requirements.txt': file_sha256('tests/ci/semgrep-requirements.txt'),
        'tests/ci/package.json': file_sha256('tests/ci/package.json'),
        'tests/ci/package-lock.json': file_sha256('tests/ci/package-lock.json'),
    }

    manifest_out = Path(args.output).resolve()
    artifacts = {}
    seen = set()  # dedupe by absolute path so the same evidence is recorded once
    for p in sorted(evidence_dir.rglob('*')) if evidence_dir.is_dir() else []:
        if p.is_file() and p.resolve() != manifest_out:
            rel = str(p.relative_to(evidence_dir))
            seen.add(str(p.resolve()))
            try:
                artifacts[rel] = {'sha256': sha256_file(p), 'bytes': p.stat().st_size}
            except OSError:
                artifacts[rel] = {'sha256': 'unreadable', 'bytes': None}
    for p in screenshots + junit:
        if str(p.resolve()) in seen:
            continue
        rel = str(p.relative_to(ROOT)) if p.is_file() and p.is_relative_to(ROOT) else str(p)
        seen.add(str(p.resolve()))
        try:
            artifacts[rel] = {'sha256': sha256_file(p), 'bytes': p.stat().st_size}
        except OSError:
            artifacts[rel] = {'sha256': 'unreadable', 'bytes': None}

    embedded_version = pkg_version('embedded-postgres') if _is_importable('embedded_postgres') else 'unavailable'

    manifest = {
        'schema': 'dy-phase4b-evidence@1',
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'source_sha': git('rev-parse', 'HEAD'),
        'workflow_sha': git('rev-parse', 'HEAD:.github/workflows/phase4b-verification.yml'),
        'workflow_run_id': os.environ.get('GITHUB_RUN_ID') or 'local',
        'workflow_run_attempt': os.environ.get('GITHUB_RUN_ATTEMPT') or 'local',
        'workflow_branch': os.environ.get('GITHUB_REF_NAME') or 'local',
        'workflow_event': os.environ.get('GITHUB_EVENT_NAME') or 'local',
        'runner_os': os.environ.get('RUNNER_OS') or platform.system(),
        'runner_arch': os.environ.get('RUNNER_ARCH') or platform.machine(),
        'runner_platform': platform.platform(),
        'python_version': platform.python_version(),
        'node_version': node_version(),
        'chromium_version': chromium_version(chrome),
        'embedded_postgres_package_version': embedded_version,
        'postgres_server_version': postgres_version(),
        'dependency_locks': locks,
        'acceptance': {
            'schema': acceptance_status,
            'phase4b_complete': phase4b_complete,
            'regression_browser_restart': regression_status,
            'security_scan': security_scan_status,
            'tests_exit_code': tests_exit,
            'acceptance_json': str(acceptance),
            'acceptance_json_sha256': file_sha256(str(acceptance)) if acceptance.is_file() else 'missing',
        },
        'artifacts': artifacts,
        'note': 'No secrets are stored in this manifest. The acceptance runner and GitHub Actions retain the raw evidence; this manifest binds it to the source and workflow.',
    }

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'manifest': str(out),
                      'artifacts': len(artifacts),
                      'source_sha': manifest['source_sha'],
                      'workflow_sha': manifest['workflow_sha']}))
    return 0


def _is_importable(module: str) -> bool:
    try:
        __import__(module)
        return True
    except Exception:
        return False


if __name__ == '__main__':
    sys.exit(main())
