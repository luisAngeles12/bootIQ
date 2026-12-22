import copy
import hashlib
import json
import unittest
from auditar_confirmacion_preentrada_v1 import join,partitions,union_partitions,REFINEMENTS,NAME

def fixture():
    s=dict(asset="A",minute=60,direction="call",entry_sequence=1,regime="MIXTO",
           labels={b:"DIRECTIONAL_MATCH" for b in ("0","5","20","100")})
    seals=dict(authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
               session="s",manifest_sha256="abc")
    b=dict(seals,status="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY",
           windows={"24":{"signals":[dict(s,detector=NAME),dict(s,detector=REFINEMENTS[0])]}})
    raw=json.dumps(b).encode()
    f=dict(windows={str(n):dict(movement="OPPOSED",pressure="ALIGNED") for n in (5,15,30)},
           opening_quote_gap="FLAT")
    p=dict(seals,status="DEVELOPMENT_PRE_ENTRY_QUOTE_DIAGNOSTIC_ONLY",
           derived_report_sha256=hashlib.sha256(raw).hexdigest(),
           signals=[dict(s,session="s",groups=["REVERSAL"],features=f)])
    r=dict(seals,status="DEVELOPMENT_RECEIPT_LATENCY_ONLY",baseline_equivalent=True,confirmatory_evidence=False,
           signals=[dict(s,receipt_status="CONTEXT_IDENTICAL")])
    return b,p,r,raw

class Tests(unittest.TestCase):
    def test_exact_join(self):
        rows=join(*fixture())
        self.assertEqual(len(rows),1)
        self.assertTrue(rows[0]["retained"][REFINEMENTS[0]])
        self.assertFalse(rows[0]["retained"][REFINEMENTS[1]])
        self.assertEqual(partitions(rows)["5_movement"]["OPPOSED"]["matches"],1)

    def test_wrong_report_digest(self):
        b,p,r,raw=fixture();p["derived_report_sha256"]="wrong"
        with self.assertRaises(ValueError):join(b,p,r,raw)

    def test_wrong_label(self):
        b,p,r,raw=fixture();p["signals"][0]["labels"]=dict(p["signals"][0]["labels"],**{"100":"FLAT"})
        with self.assertRaises(ValueError):join(b,p,r,raw)

    def test_missing_pressure(self):
        b,p,r,raw=fixture();p["signals"]=[]
        with self.assertRaises(ValueError):join(b,p,r,raw)

    def test_receipt_gate(self):
        b,p,r,raw=fixture();r["signals"][0]["receipt_status"]="CONTEXT_INCOMPLETE"
        self.assertEqual(join(b,p,r,raw),[])

    def test_refinement_must_have_parent(self):
        b,p,r,raw=fixture();b["windows"]["24"]["signals"][1]["minute"]=120
        raw=json.dumps(b).encode();p["derived_report_sha256"]=hashlib.sha256(raw).hexdigest()
        with self.assertRaises(ValueError):join(b,p,r,raw)

    def test_all_state_partition(self):
        rows=join(*fixture())
        r=partitions(rows)["5_movement"]
        self.assertEqual(sum(x["candidates"] for x in r.values()),1)
        self.assertEqual(r["UNAVAILABLE"]["candidates"],0)

    def test_mechanism_overlap_descriptive(self):
        _,p,_,_=fixture()
        p["signals"][0]["groups"]=["REVERSAL","COMPRESSION"]
        r=union_partitions(p["signals"])
        self.assertEqual(r["ALL"]["total"]["candidates"],1)
        self.assertEqual(r["REVERSAL"]["total"]["candidates"],1)
        self.assertEqual(r["COMPRESSION"]["total"]["candidates"],1)

if __name__=="__main__":unittest.main()
