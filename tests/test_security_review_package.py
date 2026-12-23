"""Review package tests: local unsigned fixtures are never review evidence."""
import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from scripts.security_review_package import build

COMMIT='a'*40

def sha(data):return hashlib.sha256(data).hexdigest()

class ReviewPackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.source=self.root/'repo';self.source.mkdir();(self.source/'app.py').write_text('example\n')
        self.evidence=self.root/'evidence';self.evidence.mkdir(mode=0o700)
        self.files={'unittest.log':b'test log', 'bandit.json':b'{"results":[],"errors":[]}',
                    'semgrep.json':b'{"results":[],"errors":[]}'}
        report={'commit_sha':COMMIT,'artifacts_sha256':{name:sha(self.files[name]) for name in ('unittest.log','bandit.json','semgrep.json')}}
        self.files['acceptance.json']=json.dumps(report).encode()
        for name,data in self.files.items():
            path=self.evidence/name;path.write_bytes(data);path.chmod(0o600)
        self.destination=self.root/'review.zip'
        self.patch=patch('scripts.security_review_package.ROOT',self.source);self.patch.start()
        self.gitpatch=patch('scripts.security_review_package.git',side_effect=self.git);self.gitpatch.start()
    def tearDown(self):self.gitpatch.stop();self.patch.stop();self.tmp.cleanup()
    def git(self,*args):
        if args==('rev-parse','HEAD'):return COMMIT
        if args==('status','--porcelain','--untracked-files=normal'):return ''
        if args==('ls-files','-z'):return 'app.py\0'
        raise ValueError('unsupported test operation')

    def test_package_has_bound_material_and_refuses_overwrite(self):
        result=build(self.evidence,self.destination)
        self.assertEqual(result['status'],'UNSIGNED_REVIEW_MATERIAL_NOT_ACCEPTANCE')
        self.assertEqual(result['sha256'],sha(self.destination.read_bytes()))
        with zipfile.ZipFile(self.destination) as bundle:
            manifest=json.loads(bundle.read('manifest.json'))
            self.assertEqual(manifest['commit'],COMMIT)
            for name,digest in manifest['files'].items(): self.assertEqual(sha(bundle.read(name)),digest)
            self.assertEqual(bundle.read('source/app.py'),b'example\n')
        with self.assertRaises(FileExistsError):build(self.evidence,self.destination)

    def test_changed_evidence_or_commit_rejected(self):
        (self.evidence/'unittest.log').write_bytes(b'altered')
        with self.assertRaisesRegex(ValueError,'hash mismatch'):build(self.evidence,self.destination)
        self.assertFalse(self.destination.exists())
        (self.evidence/'unittest.log').write_bytes(self.files['unittest.log'])
        (self.evidence/'semgrep.json').write_bytes(b'{"results":[],"errors":[]}\n')
        with self.assertRaisesRegex(ValueError,'hash mismatch'):build(self.evidence,self.destination)
        (self.evidence/'semgrep.json').write_bytes(self.files['semgrep.json'])
        report=json.loads(self.files['acceptance.json']);report['commit_sha']='b'*40
        (self.evidence/'acceptance.json').write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError,'commit'):build(self.evidence,self.destination)
        self.assertFalse(self.destination.exists())

    def test_dirty_or_unsafe_source_rejected(self):
        for status,names in [(' M app.py','app.py\0'), ('','../outside\0'), ('','missing\0')]:
            def fake(*args):
                if args==('rev-parse','HEAD'):return COMMIT
                if args==('status','--porcelain','--untracked-files=normal'):return status
                if args==('ls-files','-z'):return names
            with self.subTest(status=status,names=names),patch('scripts.security_review_package.git',side_effect=fake):
                with self.assertRaises(ValueError):build(self.evidence,self.destination)
            self.assertFalse(self.destination.exists())

if __name__=='__main__':unittest.main()
