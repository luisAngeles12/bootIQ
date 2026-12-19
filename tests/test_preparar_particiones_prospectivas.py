import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import preparar_particiones_prospectivas as p


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"source"
        self.output = Path(tmp.name)/"development"
        self.batch = self.root/p.LOTE_INICIAL
        self.batch.mkdir(parents=True)
        self.hashes = {}
        self.manifest = {"mode":"PRACTICE","boundary":p.FRONTERA,
                         "research_only":True,"authorizes_trades":False,
                         "authorizes_learning":False,"start":p.FRONTERA,
                         "end_exclusive":p.CORTE_DESARROLLO,"assets":[]}
        for asset in p.ACTIVOS:
            name=asset+".csv"
            path=self.batch/name
            with path.open("w",newline="",encoding="utf-8") as f:
                w=csv.writer(f)
                w.writerow(["tipo","activo","from","open","close","max","min","volume"])
                for t in (p.FRONTERA,p.FRONTERA+60,p.FRONTERA+180):
                    w.writerow(["turbo",asset,t,10,11,12,9,1])
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            self.hashes[asset]=digest
            self.manifest["assets"].append({"activo":asset,"file":name,"sha256":digest,
                "new":3,"received":3,"duplicates":0,"max_run":2,
                "missing_minutes":(p.CORTE_DESARROLLO-p.FRONTERA)//60-3})
        self.save()
        patcher=patch.object(p,"HASHES_INICIALES",self.hashes)
        patcher.start()
        self.addCleanup(patcher.stop)

    def save(self):
        (self.batch/"manifest.json").write_text(json.dumps(self.manifest),encoding="utf-8")

    def change_row(self, column, value):
        item=self.manifest["assets"][0]
        path=self.batch/item["file"]
        with path.open(newline="",encoding="utf-8") as f:
            rows=list(csv.DictReader(f))
        rows[0][column]=value
        with path.open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        h=hashlib.sha256(path.read_bytes()).hexdigest()
        self.hashes[item["activo"]]=h
        item["sha256"]=h
        self.save()

    def test_snapshot_and_source_unchanged(self):
        before={f:f.read_bytes() for f in self.batch.iterdir()}
        m=p.preparar(self.root,self.output)
        self.assertEqual(sum(x["candles"] for x in m["files"]),15)
        self.assertEqual(len(m["files"]),5)
        self.assertTrue(m["evaluation_sealed"])
        self.assertIsNone(m["evaluation_start"])
        self.assertFalse(m["authorizes_trades"])
        self.assertFalse(m["authorizes_learning"])
        self.assertEqual(before,{f:f.read_bytes() for f in self.batch.iterdir()})
        for item in m["files"]:
            self.assertEqual(p.digest((self.output/item["file"]).read_bytes()),item["sha256"])

    def test_modified_bytes_rejected(self):
        path=self.batch/self.manifest["assets"][0]["file"]
        path.write_bytes(path.read_bytes()+b"\n")
        with self.assertRaisesRegex(ValueError,"SOURCE_HASH_MISMATCH"):
            p.preparar(self.root,self.output)
        self.assertFalse(self.output.exists())

    def test_changed_manifest_hash_cannot_override_frozen_hash(self):
        self.manifest["assets"][0]["sha256"]="0"*64
        self.save()
        with self.assertRaisesRegex(ValueError,"SOURCE_HASH_MISMATCH"):
            p.preparar(self.root,self.output)

    def test_before_boundary(self):
        self.change_row("from",p.FRONTERA-60)
        with self.assertRaisesRegex(ValueError,"INVALID_DEVELOPMENT_ROW"):
            p.preparar(self.root,self.output)

    def test_at_cutoff(self):
        self.change_row("from",p.CORTE_DESARROLLO)
        with self.assertRaisesRegex(ValueError,"INVALID_DEVELOPMENT_ROW"):
            p.preparar(self.root,self.output)

    def test_duplicate(self):
        self.change_row("from",p.FRONTERA+60)
        with self.assertRaisesRegex(ValueError,"DUPLICATE_OR_UNORDERED"):
            p.preparar(self.root,self.output)

    def test_invalid_ohlcv(self):
        self.change_row("max",8)
        with self.assertRaisesRegex(ValueError,"INVALID_OHLCV"):
            p.preparar(self.root,self.output)

    def test_missing_asset(self):
        item=self.manifest["assets"].pop()
        (self.batch/item["file"]).unlink()
        self.save()
        with self.assertRaisesRegex(ValueError,"SOURCE_FILE_SET_MISMATCH"):
            p.preparar(self.root,self.output)

    def test_inconsistent_coverage(self):
        self.manifest["assets"][0]["missing_minutes"]+=1
        self.save()
        with self.assertRaisesRegex(ValueError,"SOURCE_COVERAGE_MISMATCH"):
            p.preparar(self.root,self.output)

    def development_session(self, complete=True, unresolved=False):
        from esquema_intravela_v2 import normalize
        from almacenar_intravela_v2 import SegmentWriter
        t=1797651060
        ns=10**9
        w=SegmentWriter(self.root/"intravela","test_session",compression_level=6)
        msg=dict(name="candles-generated",msg=dict(active_id=1,at=(t+1)*ns if not unresolved else 1,
            bid=10,ask=11,value=10,candles={"60":{"from":t,"to":t+60}}))
        w.append(normalize(json.dumps(msg),ids={"1":p.ACTIVOS[0]},
                           receive_ns=(t+1)*ns,monotonic_ns=1,session="test_session",sequence=1))
        w.finish(complete=complete)
        return w.path,p.digest((w.path/"manifest.json").read_bytes()),t

    def test_audit_boundary_respects_explicit_sources_and_close(self):
        future=self.root/"capture_future"
        future.mkdir()
        (future/"manifest.json").write_text("INVALID JSON",encoding="utf-8")
        path,sha,t=self.development_session()
        before={f:f.read_bytes() for f in path.iterdir()}
        r=p.auditar_frontera(self.root,[(path,sha)])
        self.assertEqual(r["max_timestamp_ns"],(t+60)*10**9)
        self.assertEqual(r["minimum_next_m1_start"],t+120)
        self.assertEqual(len(r["sources"]),2)
        self.assertFalse(r["global_boundary_certified"])
        self.assertFalse(r["authorizes_collection"])
        self.assertFalse(r["authorizes_learning"])
        self.assertFalse(r["authorizes_trades"])
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(self.output.exists())
        self.assertEqual(before,{f:f.read_bytes() for f in path.iterdir()})

    def test_audit_boundary_rejects_digest_and_duplicates(self):
        path,sha,_=self.development_session()
        with self.assertRaisesRegex(ValueError,"INTRAVELA_MANIFEST_HASH_MISMATCH"):
            p.auditar_frontera(self.root,[(path,"0"*64)])
        with self.assertRaisesRegex(ValueError,"DUPLICATE_DEVELOPMENT_SESSION"):
            p.auditar_frontera(self.root,[(path,sha),(path,sha)])

    def test_audit_boundary_rejects_incomplete(self):
        path,sha,_=self.development_session(complete=False)
        with self.assertRaisesRegex(ValueError,"INVALID_OR_INCOMPLETE_MANIFEST"):
            p.auditar_frontera(self.root,[(path,sha)])

    def test_audit_boundary_unresolved_time_fails_closed(self):
        path,sha,_=self.development_session(unresolved=True)
        with self.assertRaisesRegex(ValueError,"UNRESOLVED_DEVELOPMENT_TIMESTAMP"):
            p.auditar_frontera(self.root,[(path,sha)])

    def test_audit_m1_only_not_global(self):
        r=p.auditar_frontera(self.root)
        self.assertEqual(r["max_timestamp_ns"],(p.FRONTERA+240)*10**9)
        self.assertEqual(r["minimum_next_m1_start"],p.FRONTERA+300)
        self.assertFalse(r["global_boundary_certified"])
        self.assertEqual(len(r["sources"]),1)

    def test_existing_output(self):
        p.preparar(self.root,self.output)
        with self.assertRaisesRegex(FileExistsError,"OUTPUT_EXISTS"):
            p.preparar(self.root,self.output)

    def test_future_capture_never_opened(self):
        future=self.root/"capture_future"
        future.mkdir()
        (future/"manifest.json").write_text("INVALID JSON",encoding="utf-8")
        self.assertEqual(sum(x["candles"] for x in p.preparar(self.root,self.output)["files"]),15)

    def test_capture_lock(self):
        (self.root/".capture.lock").write_text("active")
        with self.assertRaisesRegex(RuntimeError,"CAPTURE_IN_PROGRESS"):
            p.preparar(self.root,self.output)

    def test_source_overlap(self):
        with self.assertRaisesRegex(ValueError,"SOURCE_OUTPUT_OVERLAP"):
            p.preparar(self.root,self.root/"output")

    def test_operating_authorization_rejected(self):
        self.manifest["authorizes_trades"]=True
        self.save()
        with self.assertRaisesRegex(ValueError,"INVALID_DEVELOPMENT_MANIFEST"):
            p.preparar(self.root,self.output)


if __name__=="__main__":
    unittest.main()
