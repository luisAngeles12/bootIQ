import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import ejecutar_investigacion_prospectiva as e
from motor_causal_prospectivo import Candle


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.start=1800000000
        self.end=self.start+600

    def candles(self):
        return [Candle("EURUSD-OTC",self.start+i*60,10,10+i,20,9,1)
                for i in range(10)]

    def call(self,o,m):
        return o[0].asset,"CALL"

    def put(self,o,m):
        return o[0].asset,"PUT"

    def integrate(self,rows,a=None,b=None):
        return e.integrate(rows,a or self.call,b or self.put,
                           start=self.start,end=self.end,warmup=1)

    def test_reconcile_opposite_models(self):
        r=self.integrate(self.candles())
        self.assertEqual(r["full_eligible_opportunities"],8)
        self.assertEqual(r["models"]["candidate"]["overall"]["wins"],8)
        self.assertEqual(r["models"]["baseline"]["overall"]["losses"],8)
        self.assertAlmostEqual(r["delta_pnl_83"],14.64)

    def test_abstention_smoke(self):
        r=self.integrate(self.candles(),e.abstain,e.abstain)
        self.assertEqual(r["full_eligible_opportunities"],8)
        self.assertEqual(r["delta_pnl_83"],0)
        self.assertEqual(r["models"]["candidate"]["full_action_coverage"],0)
        self.assertIsNone(r["models"]["candidate"]["overall"]["winrate"])

    def test_missing_outcomes_retained(self):
        rows=[c for i,c in enumerate(self.candles()) if i!=4]
        r=self.integrate(rows)
        self.assertEqual(r["full_eligible_opportunities"],7)
        self.assertEqual(r["missing_outcome_opportunities"],1)
        self.assertEqual(r["opportunities"],6)
        self.assertEqual(r["models"]["candidate"]["missing_selected"],1)
        self.assertEqual(r["models"]["candidate"]["full_action_coverage"],1)

    def test_identical_models(self):
        r=self.integrate(self.candles(),self.call,self.call)
        self.assertEqual(r["delta_pnl_83"],0)

    def test_flat_outcomes(self):
        rows=[Candle(c.asset,c.opened,10,10,20,9,1) for c in self.candles()]
        r=self.integrate(rows)
        self.assertEqual(r["models"]["candidate"]["flat"],8)
        self.assertIsNone(r["models"]["candidate"]["overall"]["winrate"])

    def test_reproducible(self):
        self.assertEqual(self.integrate(self.candles()),self.integrate(self.candles()))

    def test_no_authorization(self):
        r=self.integrate(self.candles())
        self.assertEqual(r["status"],"DEVELOPMENT_ONLY")
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["partial_gates_use_resolved_universe"])

    def test_replay_label_mismatch(self):
        with patch.object(e,"replay",return_value={"eligible":(("EURUSD-OTC",self.start+60),),
                         "decisions":(),"resolved":(),"missing":()}) as mocked:
            from motor_causal_prospectivo import Decision
            mocked.return_value["decisions"]=(Decision("EURUSD-OTC",self.start+60,"CALL"),)
            with self.assertRaisesRegex(ValueError,"REPLAY_LABEL_MISMATCH"):
                self.integrate(self.candles())

    def test_universe_mismatch(self):
        with patch.object(e,"replay",side_effect=[{"eligible":()}, {"eligible":(("EURUSD-OTC",self.start+60),)}]):
            with self.assertRaisesRegex(ValueError,"UNIVERSE_MISMATCH"):
                self.integrate(self.candles())


class FrozenSourceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.hashes={}
        self.manifest={"partition":"development_only","source_batch":e.LOTE_INICIAL,
                       "source_manifest_sha256":e.SOURCE_MANIFEST_HASH,"start":e.FRONTERA,
                       "end_exclusive":e.CORTE_DESARROLLO,"evaluation_sealed":True,
                       "evaluation_start":None,"authorizes_trades":False,
                       "authorizes_learning":False,"files":[]}
        for asset in e.HASHES_INICIALES:
            name=asset+".csv"
            path=self.root/name
            with path.open("w",newline="",encoding="utf-8") as f:
                w=csv.writer(f)
                w.writerow(["tipo","activo","from","open","close","max","min","volume"])
                w.writerow(["turbo",asset,e.FRONTERA,10,11,12,9,1])
            h=hashlib.sha256(path.read_bytes()).hexdigest()
            self.hashes[asset]=h
            self.manifest["files"].append({"asset":asset,"file":name,"sha256":h,
                "source_sha256":h,"candles":1,"first":e.FRONTERA,"last":e.FRONTERA})
        self.save()
        p=patch.object(e,"HASHES_INICIALES",self.hashes)
        p.start()
        self.addCleanup(p.stop)

    def save(self):
        (self.root/"manifest.json").write_text(json.dumps(self.manifest),encoding="utf-8")

    def test_valid_source(self):
        self.assertEqual(len(e.load_development(self.root)),5)

    def test_modified_source(self):
        p=self.root/self.manifest["files"][0]["file"]
        p.write_bytes(p.read_bytes()+b"\n")
        with self.assertRaisesRegex(ValueError,"HASH_MISMATCH"):
            e.load_development(self.root)

    def test_evaluation_open_rejected(self):
        self.manifest["evaluation_sealed"]=False
        self.save()
        with self.assertRaisesRegex(ValueError,"INVALID_DEVELOPMENT_MANIFEST"):
            e.load_development(self.root)

    def test_source_manifest_identity_rejected(self):
        self.manifest["source_manifest_sha256"]="0"*64
        self.save()
        with self.assertRaisesRegex(ValueError,"INVALID_DEVELOPMENT_MANIFEST"):
            e.load_development(self.root)

    def test_extra_csv_rejected(self):
        (self.root/"unexpected.csv").write_text("extra")
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_SOURCE"):
            e.load_development(self.root)

    def test_count_mismatch(self):
        self.manifest["files"][0]["candles"]=2
        self.save()
        with self.assertRaisesRegex(ValueError,"INVALID_SOURCE_SEQUENCE"):
            e.load_development(self.root)

    def test_path_traversal_rejected(self):
        self.manifest["files"][0]["file"]="../outside.csv"
        self.save()
        with self.assertRaisesRegex(ValueError,"INVALID_FILE_ID"):
            e.load_development(self.root)


if __name__=="__main__":
    unittest.main()
