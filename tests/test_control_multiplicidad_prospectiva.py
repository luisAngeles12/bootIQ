import unittest
import json
from auditar_estabilidad_condicionada import audit
import control_multiplicidad_prospectiva as m


class MultiplicityTests(unittest.TestCase):
    def report(self,days=3):
        return audit([dict(asset="A",signal_ts=i*86400,direction="UP",
                           outcome="DOWN",volatility="HIGH",range="NORMAL",
                           streak="4+") for i in range(days)])

    def test_known_holm(self):
        p=m.holm({"a":.01,"b":.04,"c":.03},("a","b","c"))
        self.assertAlmostEqual(p["a"],.03)
        self.assertAlmostEqual(p["b"],.06)
        self.assertAlmostEqual(p["c"],.06)

    def test_monotonic(self):
        p=m.holm({"a":.04,"b":.041,"c":.042},("a","b","c"))
        self.assertTrue(all(abs(v-.12)<1e-12 for v in p.values()))

    def test_cap_and_zero(self):
        p=m.holm({"a":0,"b":.8,"c":1},("a","b","c"))
        self.assertEqual(p,{"a":0,"b":1,"c":1})

    def test_ties(self):
        p=m.holm({"a":.01,"b":.01},("a","b"))
        self.assertEqual(p,{"a":.02,"b":.02})

    def test_missing_family(self):
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_HYPOTHESIS_FAMILY"):
            m.holm({"a":.01},("a","b"))

    def test_extra_family(self):
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_HYPOTHESIS_FAMILY"):
            m.holm({"a":.01,"b":.02},("a",))

    def test_duplicate_family(self):
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_HYPOTHESIS_FAMILY"):
            m.holm({"a":.01},("a","a"))

    def test_invalid_values(self):
        for p in (-.01,1.01,float("nan"),float("inf"),True,None,".01"):
            with self.subTest(p=p):
                with self.assertRaisesRegex(ValueError,"INVALID_P_VALUE"):
                    m.holm({"a":p},("a",))

    def test_family_count(self):
        r=m.review(self.report())
        self.assertEqual(r["family_size"],24)
        self.assertEqual(set(r["hypotheses"]),set(m.EXPECTED))

    def test_insufficient_days(self):
        r=m.review(self.report())
        self.assertEqual(r["inference_status"],"INSUFFICIENT_DAYS")
        self.assertIsNone(r["rejected_statistically"])
        for s in r["hypotheses"].values():
            self.assertIsNone(s["raw_p"])
            self.assertIsNone(s["holm_p"])
            self.assertEqual(s["significance"],"NOT_TESTED")

    def test_twenty_days_not_automatic(self):
        self.assertEqual(m.review(self.report(20))["inference_status"],
                         "VALID_MARGINAL_TEST_REQUIRED")

    def test_incomplete_report(self):
        r=self.report()
        del r["contexts"]["volatility:HIGH"]
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_HYPOTHESIS_FAMILY"):
            m.review(r)

    def test_unverified_inference(self):
        r=self.report()
        r["p_values"]={}
        with self.assertRaisesRegex(ValueError,"UNVERIFIED_INFERENCE"):
            m.review(r)

    def test_unsafe_report(self):
        r=self.report()
        r["authorizes_trades"]=True
        with self.assertRaisesRegex(ValueError,"UNSAFE_REPORT"):
            m.review(r)

    def test_economic_not_significance(self):
        r=m.review(self.report())
        s=r["hypotheses"]["volatility:HIGH:reversal"]
        self.assertTrue(s["economic_positive"])
        self.assertEqual(s["significance"],"NOT_TESTED")
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])
        json.dumps(r,allow_nan=False)


if __name__=="__main__":
    unittest.main()
