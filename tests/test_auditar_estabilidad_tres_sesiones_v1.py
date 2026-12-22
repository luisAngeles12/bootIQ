import copy
import unittest

from auditar_estabilidad_tres_sesiones_v1 import audit, measure, FAMILIES, BUDGETS
from auditar_robustez_familias_intravela import summary


def row(i, label="DIRECTIONAL_MATCH", asset="A", session="s"):
    return dict(detector="BASE",asset=asset,minute=i*60,direction="call",
                entry_sequence=i,regime="RANGO",session=session,labels={b:label for b in BUDGETS})


def report(i, matches=20):
    rows=[row(i*100+j,"DIRECTIONAL_MATCH" if j<matches else "DIRECTIONAL_MISMATCH")
          for j in range(20)]
    return dict(session=str(i),manifest_sha256=str(i)*64,
        market_event_span_ns=[i*100*60*10**9,(i*100+30)*60*10**9],
        status="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY",authorizes_trades=False,
        authorizes_learning=False,evaluation_sealed=True,
        windows={"24":dict(coverage={"evaluated":100},signals=rows,
                     detectors={n:{b:summary(rows if n=="BASE" else [],b) for b in BUDGETS}
                                for n in FAMILIES})})


class Tests(unittest.TestCase):
    def test_nonmatches_and_collisions(self):
        m=measure([row(1),row(1,asset="B"),row(2,"FLAT"),row(3,"UNVERIFIED"),row(4)],100)
        self.assertEqual(m["unique"]["candidates"],3)
        self.assertAlmostEqual(m["fraction"],1/3)
        self.assertEqual(m["collision_candidates"],2)
        self.assertFalse(m["meets_session_screen"])

    def test_pooled_not_sufficient(self):
        result=audit([report(1),report(2),report(3,2)])
        base=result["results"]["BASE"]
        self.assertGreater(base["pooled_fraction"],.6)
        self.assertFalse(base["meets_development_screen"])

    def test_screen_never_authorizes(self):
        r=audit([report(1),report(2),report(3)])
        self.assertTrue(r["results"]["BASE"]["meets_development_screen"])
        self.assertFalse(r["confirmatory_evidence"])
        self.assertFalse(r["authorizes_trades"])

    def test_blocks_per_session(self):
        r=audit([report(1),report(2),report(3)])
        self.assertEqual([len(x["blocks"]) for x in r["results"]["BASE"]["by_session"].values()],[1,1,1])

    def test_duplicate_overlap(self):
        with self.assertRaises(ValueError): audit([report(1),report(1),report(3)])
        r=report(2);r["market_event_span_ns"]=report(1)["market_event_span_ns"]
        with self.assertRaises(ValueError): audit([report(1),r,report(3)])

    def test_missing_or_mismatched_report(self):
        r=report(1);del r["windows"]["24"]["detectors"]["BASE"]
        with self.assertRaises(ValueError): audit([r,report(2),report(3)])
        r=report(1);r["windows"]["24"]["signals"][0]["labels"]["100"]="FLAT"
        with self.assertRaises(ValueError): audit([r,report(2),report(3)])

    def test_opposite_duplicate_rejected(self):
        r=report(1);s=copy.deepcopy(r["windows"]["24"]["signals"][0]);s["direction"]="put"
        r["windows"]["24"]["signals"].append(s)
        with self.assertRaises(ValueError): audit([r,report(2),report(3)])

if __name__=="__main__":
    unittest.main()
