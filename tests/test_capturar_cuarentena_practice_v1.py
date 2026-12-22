import json
import tempfile
import sys
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import capturar_cuarentena_practice_v1 as q
from almacenar_intravela_v2 import atomic_json

NOW=1800000000
SESSION='pilot_'+'a'*32

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'test';self.calls=[]
    def tearDown(self):self.tmp.cleanup()
    def runner(self,args,**kwargs):
        self.calls.append(args);self.assertEqual(Path(kwargs["stdout"].name).name,"supervisor.log");self.assertEqual(args[args.index('--seconds')+1],'14400');self.assertEqual(args[args.index('--attempts')+1],'1')
        return SimpleNamespace(returncode=0)
    def admit(self,dest):return dest/SESSION,'1'*64
    def bundle(self,root,pilot,sha,plan,receipt):
        self.assertFalse(receipt['confirmatory_evidence']);self.assertFalse(receipt['global_boundary_certified']);self.assertFalse(receipt['authorizes_trades'])
        return root/q.ARCHIVE
    def perform(self,**kwargs):
        return q.capture_once(self.root,clock=lambda:NOW,runner=kwargs.pop('runner',self.runner),admit=self.admit,
                              check=kwargs.pop('check',lambda *a:SESSION),bundle=kwargs.pop('bundle',self.bundle),**kwargs)
    def test_one_capture_only(self):
        r=self.perform();self.assertEqual(r['status'],'QUARANTINED_DATA_ONLY');self.assertEqual(r['temporal_status'],'KNOWN_BOUNDARY_AND_SLOT_CHECK_PASSED')
        again=self.perform();self.assertEqual(again['status'],'EXISTING_CAPTURE_REVIEW_REQUIRED')
        self.assertEqual(len(self.calls),1)
    def test_empty_existing_folder_is_safe_to_initialize(self):
        self.root.mkdir();r=self.perform()
        self.assertEqual(r['status'],'QUARANTINED_DATA_ONLY');self.assertEqual(len(self.calls),1)
    def test_existing_failed_or_running_state_is_preserved(self):
        for status in ('FAILED','RUNNING','INTERRUPTED'):
            with self.subTest(status=status):
                self.root.mkdir(exist_ok=True);state=self.root/'state.json'
                state.write_text(json.dumps({'status':status}));old=state.read_bytes()
                r=self.perform();self.assertEqual(r['status'],'EXISTING_CAPTURE_REVIEW_REQUIRED')
                self.assertEqual(r['existing_state'],status);self.assertEqual(state.read_bytes(),old)
        self.assertEqual(self.calls,[])
    def test_unknown_files_preserved_without_relaunch(self):
        self.root.mkdir();f=self.root/'unknown';f.write_bytes(b'fixture')
        self.assertEqual(self.perform()['status'],'EXISTING_CAPTURE_REVIEW_REQUIRED')
        self.assertEqual(f.read_bytes(),b'fixture');self.assertEqual(self.calls,[])
    def test_corrupt_archive_not_relaunched(self):
        self.root.mkdir();(self.root/q.ARCHIVE).write_bytes(b'invalid zip')
        r=self.perform();self.assertEqual(r['status'],'EXISTING_CAPTURE_REVIEW_REQUIRED')
        self.assertFalse(r['archive_envelope_verified']);self.assertEqual(self.calls,[])
    def test_temporal_failure_remains_quarantine(self):
        def reject(*args):raise ValueError('SOURCE_OUTSIDE_FIXED_SLOT_OR_PRIOR_DATA')
        r=self.perform(check=reject);self.assertEqual(r['temporal_status'],'TEMPORAL_REVIEW_REQUIRED');self.assertFalse(r['confirmatory_evidence'])
    def test_failed_supervisor_never_exports(self):
        with patch.object(self,'bundle') as b:
            r=self.perform(runner=lambda *a,**kw:SimpleNamespace(returncode=1));b.assert_not_called();self.assertEqual(r['status'],'FAILED')
    def test_hash_inputs_frozen_and_known_sources_required(self):
        p=q.create(NOW);self.assertGreaterEqual(len(p['prior_manifest_sha256']),259)
        self.assertFalse(p['global_boundary_certified']);self.root.mkdir();path=self.root/'plan.json';atomic_json(path,p)
        h=q.prior.digest(path.read_bytes());q.verify_frozen(p,path,h)
        path.write_text('{}');
        with self.assertRaisesRegex(ValueError,'PLAN_OR_CODE_CHANGED'):q.verify_frozen(p,path,h)
    def test_real_account_never_calls_capture(self):
        with patch.object(sys,"argv",["capture","--run"]),patch.dict(sys.modules,{"config":SimpleNamespace(MODO_CUENTA="REAL")}),patch.object(q,"capture_once") as capture:
            with self.assertRaisesRegex(RuntimeError,"PRACTICE_REQUIRED"):q.main()
            capture.assert_not_called()
    def test_next_requires_prior_recovery(self):
        with patch.object(sys,"argv",["capture","--run","--next"]),patch.dict(sys.modules,{"config":SimpleNamespace(MODO_CUENTA="PRACTICE")}),patch.object(q,"ROOT",self.root),patch.object(q,"capture_once") as capture:
            with self.assertRaisesRegex(RuntimeError,"PRIOR_RECOVERY_REQUIRED"):q.main()
            capture.assert_not_called()
    def test_no_run_flag_never_calls_capture(self):
        with patch.object(sys,"argv",["capture"]),patch.object(q,"capture_once") as capture:
            with self.assertRaises(SystemExit):q.main()
            capture.assert_not_called()
    def test_old_clock_refuses(self):
        with self.assertRaisesRegex(ValueError,'CLOCK_BEFORE_KNOWN_BOUNDARY'):q.create(100000)
    def test_archive_contains_only_allowlisted_files_and_exact_plan(self):
        self.root.mkdir();p=q.create(NOW);atomic_json(self.root/'plan.json',p);raw=(self.root/'plan.json').read_bytes()
        pilot=self.root/SESSION;pilot.mkdir();m=dict(session=SESSION,capture_state='COMPLETE',segments=[dict(file='segment_000001.jsonl.gz')]);atomic_json(pilot/'manifest.json',m)
        (pilot/'segment_000001.jsonl.gz').write_bytes(b'fixture');(pilot/'private.txt').write_text('not exported');(self.root/'supervisor.log').write_text('not exported')
        sha=q.prior.digest((pilot/'manifest.json').read_bytes());receipt=dict(status='QUARANTINED_DATA_ONLY',**q.FLAGS,session=SESSION,plan_sha256=q.prior.digest(raw),manifest_sha256=sha)
        with patch.object(q,'verify',return_value=m):dest=q.export(self.root,pilot,sha,p,receipt)
        with zipfile.ZipFile(dest) as z:
            self.assertEqual(set(z.namelist()),{'plan.json','receipt.json',SESSION+'/manifest.json',SESSION+'/segment_000001.jsonl.gz'})
            self.assertEqual(z.read('plan.json'),raw)
        found=self.perform();self.assertEqual(found['status'],'QUARANTINED_DATA_ONLY');self.assertTrue(found['existing_archive']);self.assertTrue(found['archive_envelope_verified']);self.assertEqual(self.calls,[])

if __name__=='__main__':unittest.main()
