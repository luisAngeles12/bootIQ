import hashlib
import tempfile
import unittest
from pathlib import Path
from cribar_compresion_m1 import csv_study,match_proxy,screen,proxy_label,NAME
from tests.test_estrategia_movimiento_contextual_v1 import compression,bar

def data():
    rows=compression()+[bar(24,102,103,101.9,103.1)]
    return [dict(b,**{"from":b["from"]+600},end=b["end"]+600) for b in rows]

class Tests(unittest.TestCase):
    def test_closed_history_no_target_lookahead(self):
        rows=data()
        a=screen(rows,"EURUSD-OTC")
        rows[-1]=dict(rows[-1],close=101.9)
        b=screen(rows,"EURUSD-OTC")
        self.assertEqual(len(a["signals"]),1)
        self.assertEqual(a["signals"][0]["direction"],b["signals"][0]["direction"])
        self.assertEqual(a["signals"][0]["label"],"DIRECTIONAL_MATCH")
        self.assertEqual(b["signals"][0]["label"],"DIRECTIONAL_MISMATCH")
    def test_gap_does_not_create_signal(self):
        rows=data();rows[-1]["from"]+=60;rows[-1]["end"]+=60
        self.assertEqual(screen(rows,"EURUSD-OTC")["signals"],[])
    def test_duplicate_and_bad_ohlc_rejected(self):
        rows=data()
        with self.assertRaisesRegex(ValueError,"DUPLICATE"):
            screen(rows+[rows[-1]],"EURUSD-OTC")
        rows[-1]["high"]=1
        with self.assertRaisesRegex(ValueError,"INVALID_M1_BAR"):
            screen(rows,"EURUSD-OTC")
    def test_match_does_not_hide_missing_or_changed_labels(self):
        a=dict(asset="A",minute=60,direction="call",label="DIRECTIONAL_MATCH")
        p=[a,dict(a,minute=120)]
        r=[dict(a,labels={"100":"DIRECTIONAL_MISMATCH"}),dict(a,minute=180,labels={"100":"DIRECTIONAL_MATCH"})]
        x=match_proxy(p,r)
        self.assertEqual(x["proxy_only"],1)
        self.assertEqual(x["replay_only"],1)
        self.assertEqual(x["label_transitions"],{"DIRECTIONAL_MATCH->DIRECTIONAL_MISMATCH":1})
    def test_direction_changed(self):
        p=[dict(asset="A",minute=60,direction="call",label="FLAT")]
        r=[dict(asset="A",minute=60,direction="put",labels={"100":"FLAT"})]
        self.assertEqual(match_proxy(p,r)["label_transitions"],{"DIRECTION_CHANGED":1})
    def test_csv_hash_and_mixed_asset_fail(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data.csv"
            raw=b"activo,from,open,max,min,close\nUSDJPY-OTC,600,100,102,99,101\n"
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,"CSV_HASH"):
                csv_study(p,"0"*64,"USDJPY-OTC")
            sha=hashlib.sha256(raw).hexdigest()
            with self.assertRaisesRegex(ValueError,"MIXED_ASSET"):
                csv_study(p,sha,"EURUSD-OTC")
            self.assertEqual(csv_study(p,sha,"USDJPY-OTC")["status"],"DEVELOPMENT_M1_PROXY_ONLY")

    def test_all_families_preserve_target_and_empty_variants(self):
        a=screen(data(),"EURUSD-OTC")
        b=screen(data(),"EURUSD-OTC",families=True)
        self.assertEqual(b["families"][NAME]["signals"],a["signals"])
        self.assertEqual(b["coverage"],a["coverage"])
        self.assertEqual(len(b["families"]),13)
        self.assertEqual(b["families"]["GEO_PULLBACK_TENDENCIA"]["signals"],[])
