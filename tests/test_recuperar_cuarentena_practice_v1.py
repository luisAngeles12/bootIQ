import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from almacenar_intravela_v2 import atomic_json
import capturar_cuarentena_practice_v1 as q
import recuperar_cuarentena_practice_v1 as r

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/'root';self.root.mkdir()
        plan=q.create(1800000000);atomic_json(self.root/'plan.json',plan)
        atomic_json(self.root/'state.json',dict(status='RUNNING',**q.FLAGS,plan_sha256=q.prior.digest((self.root/'plan.json').read_bytes())))
        sup=self.root/'capture'/('supervisor_'+'a'*32);self.pilot=sup/'attempt_01'/('pilot_'+'b'*32)
        self.pilot.mkdir(parents=True);atomic_json(sup/'supervisor.json',{'status':'RUNNING'})
    def tearDown(self):self.tmp.cleanup()
    def raw(self,kind,count=5):
        m=dict(session=self.pilot.name,capture_state=kind,records=count,segments=[{'file':'segment_000001.jsonl.gz'}] if count else [])
        atomic_json(self.pilot/'manifest.json',m)
        if count:(self.pilot/'segment_000001.jsonl.gz').write_bytes(b'fixture')
        return m
    def test_complete_capture_preserves_original_state(self):
        m=self.raw('COMPLETE');state=(self.root/'state.json').read_bytes()
        with patch.object(r,'verify',return_value=m):
            result=r.recover(self.root)
        self.assertEqual(result['status'],'RECOVERED_DIAGNOSTIC_ONLY')
        self.assertFalse(result['confirmatory_evidence']);self.assertEqual(result['records'],5)
        self.assertEqual(state,(self.root/'state.json').read_bytes())
        self.assertEqual(r.recover(self.root)['status'],'RECOVERY_ARCHIVE_ALREADY_PRESENT')
    def test_prefix_only_exports_sealed_files(self):
        m=self.raw('INCOMPLETE');(self.pilot/'segment_000002.jsonl.part').write_bytes(b'not sealed')
        with patch.object(r,'verify_sealed_prefix',return_value=m):
            result=r.recover(self.root)
        self.assertTrue(result['unsealed_suffix_excluded'])
        with zipfile.ZipFile(self.root/r.ARCHIVE) as z:
            self.assertEqual(set(z.namelist()),{'plan.json','receipt.json',self.pilot.name+'/manifest.json',self.pilot.name+'/segment_000001.jsonl.gz'})
    def test_interruption_metadata_filters_private_values(self):
        atomic_json(self.pilot.parent/(self.pilot.name+'_failure.json'),dict(status='CAPTURE_INTERRUPTED',session=self.pilot.name,
                    reason='SESSION_LOST',written=25243,accepted=30000,ignored=123,consumer_alive=False,private='do not export'))
        d=r.interruption_summary(self.root)
        self.assertEqual(d['failure_reason'],'SESSION_LOST');self.assertEqual(d['written'],25243)
        self.assertNotIn('private',d);self.assertNotIn('private',json.dumps(d))
    def test_original_plan_hash_required(self):
        self.raw('COMPLETE');(self.root/'plan.json').write_text('{}')
        with self.assertRaisesRegex(ValueError,'ORIGINAL_PLAN_MISMATCH'):r.recover(self.root)
        self.assertFalse((self.root/r.ARCHIVE).exists())
    def test_zero_sealed_records(self):
        m=self.raw('INCOMPLETE',0)
        with patch.object(r,'verify_sealed_prefix',return_value=m):
            self.assertEqual(r.recover(self.root)['status'],'NO_SEALED_RECORDS')
        self.assertFalse((self.root/r.ARCHIVE).exists())
    def test_integrity_failure_no_export(self):
        self.raw('INCOMPLETE')
        with patch.object(r,'verify_sealed_prefix',side_effect=ValueError('bad')):
            with self.assertRaises(ValueError):r.recover(self.root)
        self.assertFalse((self.root/r.ARCHIVE).exists())

if __name__=='__main__':unittest.main()
