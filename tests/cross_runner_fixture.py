"""Synthetic-only paper snapshot exchange between CI jobs; no off-host acceptance."""
import base64
import hashlib
import json
import os
import sys
import tempfile
import zlib
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nexus_ai.engine import NexusEngine
from nexus_ai.market_data import Quote
from nexus_ai.risk import OrderIntent
from nexus_ai.store import Store
from scripts.paper_recovery import snapshot, restore

ACCOUNT='paper-champion-momentum'
ORDER=OrderIntent('synthetic-recovery-order', ACCOUNT, 'EURUSD.SPOT', 'BUY', 1000)
QUOTE=Quote('EURUSD.SPOT',1.08,1.0801,datetime(2025,1,1,tzinfo=timezone.utc),1,'SYNTHETIC_REPLAY')
LIMIT=4*1024*1024


def state_hash(account):
    return hashlib.sha256(json.dumps(asdict(account),sort_keys=True,separators=(',',':')).encode()).hexdigest()


def create():
    with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'NEXUS_ENV':'staging'}):
        root=Path(root); root.chmod(0o700); db=root/'paper.db'
        store=Store(db); db.chmod(0o600)
        try:
            engine=NexusEngine(store);engine.paper.submit(ORDER,QUOTE);engine.set_kill_switch(True)
            expected_state=state_hash(engine.paper.get_account(ACCOUNT))
            report=snapshot(db,root/'snapshot.db')
            raw=(root/'snapshot.db').read_bytes()
            if len(raw)>LIMIT: raise ValueError('fixture exceeds limit')
            return {'fixture': 'SYNTHETIC_ONLY', 'archive':base64.b64encode(zlib.compress(raw,9)).decode('ascii'),
                    'sha256':report['sha256'], 'sequence':report['sequence'], 'account_sha256':expected_state}
        finally:store.close()


def recover(bundle):
    if bundle.get('fixture')!='SYNTHETIC_ONLY': raise ValueError('not the synthetic fixture')
    encoded=bundle['archive']
    if not isinstance(encoded,str) or len(encoded)>LIMIT: raise ValueError('fixture input too large')
    compressed=base64.b64decode(encoded,validate=True)
    dec=zlib.decompressobj(); raw=dec.decompress(compressed,LIMIT+1)
    if len(raw)>LIMIT or not dec.eof or dec.unused_data or dec.unconsumed_tail:
        raise ValueError('invalid or oversized fixture')
    with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'NEXUS_ENV':'staging'}):
        root=Path(root);root.chmod(0o700);source=root/'source.db'
        source.write_bytes(raw);source.chmod(0o600)
        report=restore(source,root/'restored.db',bundle['sha256'])
        if report['sequence']!=bundle['sequence'] or not report['kill_switch_active']:
            raise ValueError('journal sequence or stop differs')
        store=Store(root/'restored.db')
        try:
            engine=NexusEngine(store)
            if state_hash(engine.paper.get_account(ACCOUNT))!=bundle['account_sha256']:
                raise ValueError('account state differs')
            engine.set_kill_switch(False,'CONFIRM')
            prior=engine.paper.sequence
            engine.paper.submit(ORDER,QUOTE)
            if engine.paper.sequence != prior or len(engine.paper.orders)!=1:
                raise ValueError('duplicate order changed recovery state')
        finally:store.close()
        return {'status':'SYNTHETIC_RECOVERY_VERIFIED','sha256':report['sha256'],
                'sequence':report['sequence'],'account_sha256':bundle['account_sha256'],
                'kill_switch_restored':True,'duplicate_unchanged':True}


def main():
    if sys.argv[1:] == ['create']:
        print(json.dumps(create(),sort_keys=True)); return 0
    if sys.argv[1:] == ['recover']:
        bundle=json.loads(os.environ['DY_SYNTHETIC_FIXTURE'])
        print(json.dumps(recover(bundle),sort_keys=True)); return 0
    raise ValueError('expected create or recover')

if __name__=='__main__':raise SystemExit(main())
