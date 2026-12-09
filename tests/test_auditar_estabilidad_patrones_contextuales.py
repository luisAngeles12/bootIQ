import json
import unittest
import auditar_estabilidad_patrones_contextuales as m


class StabilityTests(unittest.TestCase):
    def row(self,t=0,a="A",outcome="CALL",present=True):
        return dict(asset=a,signal_ts=t,outcome=outcome,recent_direction=1,
                    regime="LATERAL:NORMAL",patterns={"REJECTION_CONFIRM":"CALL"} if present else {})

    def result(self,rows,name="ALL_ASSETS"):
        return m.audit(rows)["universes"][name]["combinations"]["LATERAL:NORMAL:REJECTION_CONFIRM:PERSISTENCE"]

    def test_complete_family(self):
        r=m.audit([self.row()])
        self.assertEqual(len(r["sensitivity"]),96)
        self.assertEqual(len(r["universes"]),5)
        self.assertTrue(all(len(v["combinations"])==96 for v in r["universes"].values()))

    def test_daily_reconciliation(self):
        s=self.result([self.row(),self.row(86400,outcome="PUT")])
        self.assertEqual(s["active_binary_days"],2)
        self.assertEqual(s["positive_both_days"],1)
        self.assertEqual(s["overall"]["n"],2)
        self.assertEqual(s["max_day_win_share"],1.)

    def test_asset_concentration(self):
        s=self.result([self.row(),self.row(60),self.row(0,"B")])
        self.assertAlmostEqual(s["max_asset_binary_share"],2/3)

    def test_simultaneous(self):
        rows=[self.row(),self.row(0,"B")]
        self.assertEqual(self.result(rows)["simultaneous_excess"],1)
        self.assertEqual(self.result(rows,"S0")["simultaneous_excess"],0)

    def test_nonbinary(self):
        s=self.result([self.row(outcome="FLAT"),self.row(60,outcome="MISSING")])
        self.assertEqual(s["overall"]["n"],0)
        self.assertEqual(s["overall"]["flat"],1)
        self.assertEqual(s["overall"]["missing"],1)
        self.assertIsNone(s["max_asset_binary_share"])

    def test_empty_days_retained(self):
        s=self.result([self.row(),self.row(86400,present=False)])
        self.assertEqual(len(s["by_day"]),2)
        self.assertEqual(s["active_binary_days"],1)
        self.assertEqual(s["days_shortfall"],18)

    def test_shortfall(self):
        self.assertEqual(self.result([self.row()])["sample_shortfall"],199)

    def test_coverage(self):
        s=self.result([self.row(),self.row(60,present=False)])
        self.assertEqual(s["overall"]["coverage"],.5)

    def test_selector_before_filter(self):
        s=self.result([self.row(present=False),self.row(0,"B")],"S0")
        self.assertEqual(s["overall"]["selected"],0)

    def test_zero_direction(self):
        r=self.row()
        r["recent_direction"]=0
        self.assertEqual(self.result([r])["overall"]["selected"],0)

    def test_no_promotion(self):
        r=m.audit([self.row()])
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertEqual(r["inference_status"],"NOT_TESTED")
        self.assertTrue(all(s["target_selectors"]==0 for s in r["sensitivity"].values()))
        json.dumps(r,allow_nan=False)

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SELECTOR_ID"):
            m.audit([self.row(),self.row()])


if __name__=="__main__":
    unittest.main()
