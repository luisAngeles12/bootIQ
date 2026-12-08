import json
import tempfile
import unittest
from pathlib import Path
from recopilar_velas_prospectivas import (
    FRONTERA, ACTIVOS, recuperar, recopilar, verificar_capturas, inventario
)

A,B=ACTIVOS[:2]
T=FRONTERA


class FakeIQ:
    def __init__(self):
        self.mode="PRACTICE"
        self.calls=[]
        self.fail=None
        self.price=10
        self.server=T+2000*60
        self.gap=None

    def get_balance_mode(self):
        return self.mode

    def get_server_timestamp(self):
        return self.server

    def get_candles(self,asset,duration,count,end):
        self.calls.append((asset,duration,count,end))
        if asset==self.fail:
            raise RuntimeError("TEST_FAILURE")
        return [{"from":t,"open":self.price,"close":self.price,
                 "max":self.price+1,"min":self.price-1,"volume":1}
                for t in range(end-count*60,end,60) if t!=self.gap]


class CollectorTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.iq=FakeIQ()

    def capture(self,assets=(A,)):
        return recopilar(self.iq,self.root,T,T+600,assets)

    def test_real_blocked(self):
        self.iq.mode="REAL"
        with self.assertRaisesRegex(RuntimeError,"PRACTICE_REQUIRED"):
            self.capture()
        self.assertEqual(self.iq.calls,[])

    def test_boundary(self):
        with self.assertRaisesRegex(ValueError,"INVALID_INTERVAL"):
            recopilar(self.iq,self.root,T-60,T+60,(A,))
        self.assertEqual(self.iq.calls,[])

    def test_future_blocked(self):
        self.iq.server=T+599
        with self.assertRaisesRegex(ValueError,"UNCLOSED_INTERVAL"):
            self.capture()
        self.assertEqual(self.iq.calls,[])

    def test_pagination(self):
        rows=recuperar(self.iq,A,T,T+1500*60)
        self.assertEqual(len(rows),1500)
        self.assertEqual(rows[0]["from"],T)
        self.assertEqual(rows[-1]["from"],T+1499*60)
        self.assertGreater(len(self.iq.calls),1)

    def test_repeat(self):
        first=self.capture()
        second=self.capture()
        self.assertEqual(first["assets"][0]["new"],10)
        self.assertEqual(second["assets"][0]["new"],0)
        self.assertEqual(second["assets"][0]["duplicates"],10)
        self.assertEqual(len(inventario(self.root,A)),10)
        verificar_capturas(self.root)

    def test_conflict(self):
        self.capture()
        self.iq.price=20
        with self.assertRaisesRegex(ValueError,"CONFLICT_WITH_PREVIOUS_CAPTURE"):
            self.capture()
        self.assertEqual(len(list(self.root.glob("capture_*"))),1)
        verificar_capturas(self.root)

    def test_failed_batch(self):
        self.iq.fail=B
        with self.assertRaisesRegex(RuntimeError,"TEST_FAILURE"):
            self.capture((A,B))
        self.assertEqual(list(self.root.iterdir()),[])
        self.iq.fail=None
        self.capture((A,B))
        verificar_capturas(self.root)

    def test_previous_batch_preserved(self):
        self.capture()
        before={p:p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.iq.fail=B
        with self.assertRaisesRegex(RuntimeError,"TEST_FAILURE"):
            self.capture((A,B))
        self.assertEqual(before,{p:p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_hash_mismatch(self):
        self.capture()
        path=next(self.root.rglob("*.csv"))
        path.write_bytes(path.read_bytes()+b"\n")
        with self.assertRaisesRegex(ValueError,"CAPTURE_HASH_MISMATCH"):
            self.capture()

    def test_gap_reported(self):
        self.iq.gap=T+120
        r=self.capture()["assets"][0]
        self.assertEqual(r["received"],9)
        self.assertEqual(r["missing_minutes"],1)

    def test_lock(self):
        lock=self.root/".capture.lock"
        lock.write_text("other")
        with self.assertRaises(FileExistsError):
            self.capture()
        self.assertEqual(lock.read_text(),"other")
        self.assertEqual(self.iq.calls,[])

    def test_unmanifested_csv(self):
        (self.root/"unknown.csv").write_text("data")
        with self.assertRaisesRegex(ValueError,"UNMANIFESTED_LEGACY_CAPTURE"):
            self.capture()

    def test_duplicate_assets(self):
        with self.assertRaisesRegex(ValueError,"INVALID_ASSETS"):
            self.capture((A,A))
        self.assertEqual(self.iq.calls,[])

    def test_missing_file(self):
        self.capture()
        next(self.root.rglob("*.csv")).unlink()
        with self.assertRaisesRegex(ValueError,"CAPTURE_FILE_SET_MISMATCH"):
            verificar_capturas(self.root)


if __name__=="__main__":
    unittest.main()
