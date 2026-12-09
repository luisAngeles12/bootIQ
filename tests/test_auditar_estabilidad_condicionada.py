import json
import unittest
import auditar_estabilidad_condicionada as m


class StabilityTests(unittest.TestCase):
    def row(self,minute,asset="A",outcome="UP"):
        return dict(asset=asset,signal_ts=minute*60,direction="UP",
                    outcome=outcome,volatility="HIGH",range="NORMAL",streak="4+")

    def high(self,rows):
        return m.audit(rows)["contexts"]["volatility:HIGH"]

    def test_family_count(self):
        r=m.audit([self.row(0)])
        self.assertEqual(r["context_count"],12)
        self.assertEqual(r["directional_hypotheses"],24)

    def test_synchronized_assets(self):
        r=self.high([self.row(0),self.row(0,"B","DOWN")])
        self.assertEqual(r["blocks"]["30"]["blocks"],1)
        self.assertEqual(r["blocks"]["30"]["tied"],1)

    def test_block_boundaries(self):
        r=self.high([self.row(i) for i in (0,29,30,59,60,119,120)])
        self.assertEqual([r["blocks"][str(i)]["blocks"] for i in (30,60,120)],[5,3,2])

    def test_direction_majority(self):
        r=self.high([self.row(0),self.row(30,outcome="DOWN"),self.row(60),
                     self.row(60,"B","DOWN")])
        s=r["blocks"]["30"]
        self.assertEqual((s["persistence_majority"],s["reversal_majority"],s["tied"]),(1,1,1))

    def test_nonbinary_blocks(self):
        r=self.high([self.row(0,outcome="FLAT"),self.row(30,outcome="MISSING")])
        self.assertEqual(r["blocks"]["30"]["blocks"],2)
        self.assertEqual(r["blocks"]["30"]["binary_blocks"],0)
        self.assertEqual(r["overall"]["flat"],1)
        self.assertEqual(r["overall"]["missing"],1)

    def test_payout(self):
        r=self.high([self.row(0),self.row(1,outcome="DOWN"),self.row(2,outcome="DOWN")])
        self.assertEqual(r["reversal_pnl83"],.66)
        self.assertEqual(r["persistence_pnl83"],-1.17)
        self.assertEqual(r["reversal_pnl75"],.5)

    def test_daily_reconciliation(self):
        r=self.high([self.row(0),self.row(1440),self.row(2880,outcome="DOWN")])
        self.assertEqual(len(r["daily"]),3)
        self.assertEqual(sum(s["binary"] for s in r["daily"].values()),r["overall"]["binary"])

    def test_empty_context_retained(self):
        r=m.audit([self.row(0)])["contexts"]["volatility:LOW"]
        self.assertEqual(r["overall"]["opportunities"],0)
        self.assertEqual(r["blocks"]["30"]["blocks"],0)

    def test_insufficient_days(self):
        r=m.audit([self.row(1440*i) for i in range(3)])
        self.assertEqual(r["inference_status"],"INSUFFICIENT_DAYS")
        self.assertIsNone(r["p_values"])
        self.assertIsNone(r["adjusted_p_values"])

    def test_twenty_days_not_automatic_inference(self):
        r=m.audit([self.row(1440*i) for i in range(20)])
        self.assertEqual(r["inference_status"],"NOT_IMPLEMENTED")
        self.assertIsNone(r["p_values"])

    def test_empty_input(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_CONTEXTS"):
            m.audit([])

    def test_order_invariance(self):
        rows=[self.row(0),self.row(30,outcome="DOWN")]
        self.assertEqual(m.audit(rows),m.audit(rows[::-1]))

    def test_flags_json(self):
        r=m.audit([self.row(0)])
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        json.dumps(r,allow_nan=False)


if __name__=="__main__":
    unittest.main()
