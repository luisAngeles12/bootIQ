import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from auditar_repositorios_m1_v1 import load_repository,prepare


def source(name, times, asset='EURUSD-OTC'):
    return dict(sha256=name,archive=name,member=name,asset=asset,bars=[dict(**{'from':t},end=t+60) for t in times])


class Tests(unittest.TestCase):
    def test_only_original_m1_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'snapshot.zip'
            header='activo,from,open,max,min,close\nEURUSD-OTC,180,1,2,0.5,1.5\n'
            prefix='bootIQ-bootiq-v3-auditoria/'
            with zipfile.ZipFile(p,'w') as z:
                z.writestr(prefix+'data_backtest/turbo_EURUSD-OTC.csv',header)
                z.writestr(prefix+'data_backtest_oos3_d6/turbo_EURUSD-OTC.csv','not a valid CSV')
                z.writestr(prefix+'config.py','not read')
            with self.assertRaisesRegex(ValueError,'HASH_MISMATCH'):load_repository(p,'0'*64)
            result=load_repository(p,hashlib.sha256(p.read_bytes()).hexdigest())
            self.assertEqual(len(result),1)
            self.assertEqual(result[0]['bars'][0]['from'],180)
    def test_excludes_prior_and_candidate_overlap(self):
        prior=[source('prior',[60,120])]; a=source('a',[60,120,180,240]); b=source('b',[240,300,360])
        raw,kept,counts=prepare(prior,[a,b,a])
        self.assertEqual(len(raw),2)
        self.assertEqual([[x['from'] for x in s['bars']] for s in kept],[[180],[300,360]])
        self.assertEqual(sum(x['count'] for x in counts if x['metric']=='candidate_overlap_removed'),2)
        self.assertEqual(sum(x['count'] for x in counts if x['metric']=='prior_overlap_removed'),2)
    def test_cross_asset_does_not_exclude(self):
        _,kept,_=prepare([source('prior',[60,120])],[source('b',[60,120],asset='GBPUSD-OTC')])
        self.assertEqual(len(kept[0]['bars']),2)
    def test_hash_mismatch_between_snapshots(self):
        with self.assertRaisesRegex(ValueError,'HASH_CONTENT_MISMATCH'):
            prepare([source('old',[60])],[source('a',[60]),source('a',[120])])
