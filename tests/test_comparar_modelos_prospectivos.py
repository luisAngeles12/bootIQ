import unittest
from datetime import datetime, timezone
from unittest.mock import patch
import comparar_modelos_prospectivos as c

class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.t=int(datetime(2026,12,9,tzinfo=timezone.utc).timestamp())
        self.days=["2026-12-09","2026-12-10"]

    def row(self,i=0,candidate="CALL",baseline="PUT",outcome="CALL",asset="EURUSD-OTC"):
        t=self.t+i*60
        return dict(id=f"{asset}:{i}",asset=asset,signal_ts=t,maturity_ts=t+60,
                    candidate=candidate,baseline=baseline,outcome=outcome)

    def compare(self,rows):
        return c.compare(rows,self.days)

    def test_identical_models(self):
        m=self.compare([self.row(baseline="CALL")])
        self.assertEqual(m["delta_pnl_83"],0)
        self.assertEqual(m["paired_day_bootstrap_lower_95"],0)
        self.assertEqual(m["common"],1)

    def test_opposite_directions(self):
        m=self.compare([self.row()])
        self.assertAlmostEqual(m["delta_pnl_83"],1.83)
        self.assertAlmostEqual(m["delta_pnl_75"],1.75)
        self.assertEqual(m["opposite"],1)

    def test_candidate_loss(self):
        m=self.compare([self.row(outcome="PUT")])
        self.assertAlmostEqual(m["delta_pnl_83"],-1.83)

    def test_exclusive_selections(self):
        m=self.compare([self.row(baseline="SKIP"),self.row(1,candidate="SKIP")])
        self.assertEqual(m["candidate_only"],1)
        self.assertEqual(m["baseline_only"],1)
        self.assertAlmostEqual(m["delta_pnl_83"],1.83)

    def test_flat_is_separate(self):
        m=self.compare([self.row(outcome="FLAT")])
        for model in m["models"].values():
            self.assertEqual(model["flat"],1)
            self.assertEqual(model["selected_including_flat"],1)
            self.assertEqual(model["action_coverage"],1)
            self.assertIsNone(model["overall"]["winrate"])
        self.assertEqual(m["delta_pnl_83"],0)

    def test_skip_counts_in_denominator(self):
        m=self.compare([self.row(),self.row(1,candidate="SKIP",baseline="SKIP")])
        self.assertEqual(m["opportunities"],2)
        self.assertEqual(m["models"]["candidate"]["action_coverage"],.5)
        self.assertAlmostEqual(m["delta_per_opportunity"],.915)

    def test_empty(self):
        m=self.compare([])
        self.assertIsNone(m["delta_per_opportunity"])
        self.assertIsNone(m["paired_day_bootstrap_lower_95"])

    def test_duplicate_id(self):
        a,b=self.row(),self.row(1)
        b["id"]=a["id"]
        with self.assertRaisesRegex(ValueError,"INVALID_ID"):
            self.compare([a,b])

    def test_duplicate_opportunity_different_id(self):
        a,b=self.row(),self.row()
        b["id"]="other"
        with self.assertRaisesRegex(ValueError,"DUPLICATE_OR_UNORDERED"):
            self.compare([a,b])

    def test_unordered(self):
        with self.assertRaisesRegex(ValueError,"DUPLICATE_OR_UNORDERED"):
            self.compare([self.row(1),self.row()])

    def test_overlap_cross_asset(self):
        with self.assertRaisesRegex(ValueError,"OVERLAPPING_SELECTION"):
            self.compare([self.row(),self.row(asset="GBPUSD-OTC")])

    def test_flat_still_occupies_interval(self):
        with self.assertRaisesRegex(ValueError,"OVERLAPPING_SELECTION"):
            self.compare([self.row(outcome="FLAT"),self.row(asset="GBPUSD-OTC")])

    def test_models_may_select_different_assets_same_minute(self):
        m=self.compare([self.row(baseline="SKIP"),self.row(candidate="SKIP",asset="GBPUSD-OTC")])
        self.assertEqual(m["candidate_only"],1)
        self.assertEqual(m["baseline_only"],1)

    def test_invalid_horizon(self):
        a=self.row()
        a["maturity_ts"]+=60
        with self.assertRaisesRegex(ValueError,"INVALID_M1_INTERVAL"):
            self.compare([a])

    def test_invalid_action(self):
        with self.assertRaisesRegex(ValueError,"INVALID_ACTION_OR_OUTCOME"):
            self.compare([self.row(candidate="BUY")])

    def test_invalid_outcome(self):
        with self.assertRaisesRegex(ValueError,"INVALID_ACTION_OR_OUTCOME"):
            self.compare([self.row(outcome="WIN")])

    def test_outside_calendar(self):
        with self.assertRaisesRegex(ValueError,"OUTSIDE_CALENDAR"):
            self.compare([self.row(2880)])

    def test_bootstrap_reproducible(self):
        rows=[self.row(),self.row(1440,outcome="PUT")]
        self.assertEqual(self.compare(rows),self.compare(rows))

    def test_daily_and_asset_reconciliation(self):
        m=self.compare([self.row(),self.row(1440,asset="GBPUSD-OTC",baseline="SKIP")])
        for group in ("daily","assets"):
            self.assertAlmostEqual(sum(x["delta_pnl_83"] for x in m[group].values()),m["delta_pnl_83"])
            self.assertEqual(sum(x["opportunities"] for x in m[group].values()),2)

    def test_never_authorizes(self):
        m=self.compare([self.row()])
        self.assertEqual(m["status"],"DESCRIPTIVE_ONLY")
        self.assertFalse(m["authorizes_trades"])
        self.assertFalse(m["authorizes_learning"])

if __name__=="__main__":
    unittest.main()
