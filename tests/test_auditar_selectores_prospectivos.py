import json
import unittest
import auditar_selectores_prospectivos as m


class SelectorTests(unittest.TestCase):
    def row(self,t,a,outcome="CALL"):
        return dict(asset=a,signal_ts=t,regime="TREND_UP:EXPANSION",
                    outcome=outcome,recent_direction=1,
                    probabilities={n:.7 for n in m.MODELS})

    def rows(self):
        return [self.row(t,a) for t in (0,60,120) for a in ("A","B","C")]

    def test_alphabetical(self):
        self.assertEqual([r["asset"] for r in m.select(self.rows())["S0"]],["A"]*3)

    def test_reverse(self):
        self.assertEqual([r["asset"] for r in m.select(self.rows())["S1"]],["C"]*3)

    def test_rotation(self):
        self.assertEqual([r["asset"] for r in m.select(self.rows())["S2"]],["A","B","C"])

    def test_order_invariance(self):
        rows=self.rows()
        self.assertEqual(m.select(rows),m.select(rows[::-1]))

    def test_outcome_probability_invariance(self):
        rows=self.rows()
        altered=[dict(r,outcome="PUT",probabilities={n:.1 for n in m.MODELS}) for r in rows]
        def identities(rs):
            return {k:[(r["asset"],r["signal_ts"]) for r in v] for k,v in m.select(rs).items()}
        self.assertEqual(identities(rows),identities(altered))

    def test_prefix_invariance(self):
        rows=self.rows()
        a=m.select(rows[:6])
        b=m.select(rows)
        self.assertEqual(a,{k:v[:2] for k,v in b.items()})

    def test_available_assets(self):
        rows=[self.row(0,"A"),self.row(60,"B")]
        for selected in m.select(rows).values():
            self.assertEqual(selected,rows)

    def test_duplicate_rejected(self):
        rows=self.rows()
        with self.assertRaisesRegex(ValueError,"INVALID_SELECTOR_ID"):
            m.select(rows+[rows[0]])

    def test_empty_rejected(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_SELECTOR_UNIVERSE"):
            m.select([])

    def test_unaligned_rejected(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SELECTOR_ID"):
            m.select([self.row(1,"A")])

    def test_full_reconciliation(self):
        r=m.audit(self.rows())
        self.assertEqual(r["opportunities"],9)
        self.assertEqual(r["minutes"],3)
        self.assertEqual(len(r["sensitivity"]),108)
        self.assertEqual(len(r["by_asset"]),3)
        for s in r["selectors"].values():
            self.assertEqual(s["overall"]["opportunities"],3)
            self.assertEqual(sum(s["asset_counts"].values()),3)
            self.assertEqual(sum(g["opportunities"] for g in s["regimes"].values()),3)

    def test_sensitivity(self):
        r=m.audit(self.rows())["sensitivity"]["TREND_UP:EXPANSION:CALL"]
        self.assertEqual(r["positive_both"],4)
        self.assertEqual(r["at_least_60"],4)
        self.assertEqual(r["sample_at_least_200"],0)
        self.assertEqual(r["min_winrate"],1.)
        for s in r["selectors"].values():
            self.assertEqual(s["coverage_total_minutes"],1.)

    def test_missing_not_replaced(self):
        rows=self.rows()
        rows[0]["outcome"]="MISSING"
        r=m.audit(rows)["selectors"]["S0"]["overall"]["models"]["CALL"]
        self.assertEqual((r["missing"],r["n"],r["selected"]),(1,2,3))

    def test_empty_regime(self):
        r=m.audit(self.rows())["sensitivity"]["LATERAL:NORMAL:CALL"]
        self.assertIsNone(r["min_winrate"])
        self.assertEqual(r["positive_both"],0)

    def test_flags(self):
        r=m.audit(self.rows())
        self.assertTrue(r["evaluation_sealed"])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        json.dumps(r,allow_nan=False)


if __name__=="__main__":
    unittest.main()
