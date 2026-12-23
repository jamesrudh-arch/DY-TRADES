"""Build an unsigned, commit-bound review package from a clean checkout.

This prepares material for an independent reviewer; it is not a review,
attestation, independent evidence or acceptance of Phase 4B. Reviewers should
compare the source to the public Git commit and independently rerun the scans.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import stat
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nexus_ai.staging_security import _private_file
from scripts.phase4b_acceptance import ROOT, git
from scripts.staging_backup import _publish

MAX_FILE = 20 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_FILES = 10000
ARTIFACTS = ('acceptance.json', 'unittest.log', 'bandit.json', 'semgrep.json')


def read_bounded(path):
    with path.open('rb') as stream:
        content = stream.read(MAX_FILE + 1)
    if len(content) > MAX_FILE:
        raise ValueError('package input exceeds limit')
    return content


def digest(data): return hashlib.sha256(data).hexdigest()


def build(evidence_dir, destination):
    destination, evidence_dir = Path(destination), Path(evidence_dir)
    _private_file(destination, must_exist=False)
    if destination.exists(): raise FileExistsError('package destination must be new')
    commit = git('rev-parse', 'HEAD')
    if git('status', '--porcelain', '--untracked-files=normal'):
        raise ValueError('clean checkout required')
    artifacts = {}
    for name in ARTIFACTS:
        path = evidence_dir / name
        _private_file(path, must_exist=True)
        artifacts[name] = read_bounded(path)
    report = json.loads(artifacts['acceptance.json'])
    if report.get('commit_sha') != commit:
        raise ValueError('evidence commit does not match checkout')
    hashes = report.get('artifacts_sha256')
    if not isinstance(hashes, dict) or any(hashes.get(name) != digest(artifacts[name]) for name in ('unittest.log', 'bandit.json', 'semgrep.json')):
        raise ValueError('acceptance artifact hash mismatch')
    bandit, semgrep = json.loads(artifacts['bandit.json']), json.loads(artifacts['semgrep.json'])
    if not all(isinstance(scan.get('results'), list) and isinstance(scan.get('errors'), list) for scan in (bandit, semgrep)):
        raise ValueError('invalid scanner evidence schema')
    names = git('ls-files', '-z').split('\x00')
    if names and names[-1] == '': names.pop()
    if not names or len(names) > MAX_FILES or len(set(names)) != len(names):
        raise ValueError('invalid tracked source list')
    files = {}
    total_size = sum(map(len, artifacts.values()))
    for name in names:
        path = PurePosixPath(name)
        if not name or path.is_absolute() or any(part in ('', '.', '..') for part in path.parts):
            raise ValueError('unsafe tracked path')
        source = ROOT.joinpath(*path.parts)
        if source.is_symlink() or not source.is_file() or not source.resolve().is_relative_to(ROOT):
            raise ValueError('tracked source must be a regular in-tree file')
        content = read_bounded(source)
        total_size += len(content)
        if total_size > MAX_TOTAL:
            raise ValueError('package input exceeds total size limit')
        files['source/' + name] = content
    for name, data in artifacts.items(): files['evidence/' + name] = data
    scope = {
        'schema':'dy-security-review-scope@1', 'commit':commit,
        'required_reviewer':'Independent human or verifiable independent organization; assess conflicts of interest and credentials.',
        'scope':['Authentication and authorization','Input validation, subprocess and network boundaries',
                 'Paper-only isolation, risk, kill switch, pending orders and journal consistency',
                 'Attestations, signer trust, time authenticity and replay controls',
                 'Provider data origin, rights and lifecycle','Encrypted backup, key custody and independent recovery',
                 'Dependency security, CI and all scanner findings'],
        'requested_report':['Reviewed exact commit','Reviewer identity and independence','Review date',
                            'Scope and methodology','Findings with severity and evidence',
                            'Remediation and re-verification','Disposition of every scanner finding'],
        'note':'Unsigned operator-created package, not a review or proof of independent origin; verify the Git tree and rerun scans independently.',
    }
    files['review-scope.json'] = (json.dumps(scope, indent=2, sort_keys=True) + '\n').encode()
    manifest = {'schema':'dy-security-review-package@1', 'commit':commit,
                'files':{name:digest(data) for name, data in sorted(files.items())},
                'status':'UNSIGNED_REVIEW_MATERIAL_NOT_ACCEPTANCE'}
    files['manifest.json'] = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
    fd, name = tempfile.mkstemp(prefix='.security-review-', dir=destination.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, 'w+b') as raw:
            with zipfile.ZipFile(raw, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                for path, data in sorted(files.items()):
                    entry = zipfile.ZipInfo(path, (1980,1,1,0,0,0))
                    entry.compress_type = zipfile.ZIP_DEFLATED
                    entry.external_attr = (stat.S_IFREG | 0o600) << 16
                    archive.writestr(entry, data)
            raw.flush(); os.fsync(raw.fileno())
        if git('rev-parse', 'HEAD') != commit or git('status', '--porcelain', '--untracked-files=normal'):
            raise ValueError('checkout changed during packaging')
        package_hash = digest(read_bounded(temp))
        _publish(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return {'status':manifest['status'], 'commit':commit, 'sha256':package_hash,
            'tracked_files':len(names), 'note':scope['note']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-dir',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    try:
        print(json.dumps(build(args.evidence_dir,args.output),sort_keys=True)); return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print('review package failed: '+type(exc).__name__,file=sys.stderr);return 1

if __name__ == '__main__': raise SystemExit(main())
