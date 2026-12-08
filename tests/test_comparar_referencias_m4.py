import unittest
from unittest.mock import patch
from motor_causal_prospectivo import Candle
import comparar_referencias_m4 as m


class MatchedTests(unittest.TestCase):
    def setUp(self):
        self.t=1800000000
        for p in (patch.object(m,"FRONTERA",self.t-181*60),
                  patch.object(m,"CORTE_DESARROLLO",self.t+600)):
            p.start()
            self.addCleanup(p.stop)

    def candles(self,asset="A",target=12):
        return [Candle(asset,self.t-i*60,10,10,13,9,1)
                for i in range(181,0,-1)]+[Candle(asset,self.t,10,target,13,9,1)]

    def record(self,asset="A",direction="call",label="WIN"):
        return dict(activo=asset,fecha_senal=str(self.t),direccion=direction,
                    resultado_hipotetico=label,estado_operacion="CANCELADA_CEREBRO",patron="test")

    def test_correct_label(self):
        r=m.compare_matched(self.candles(),[self.record()])
        self.assertEqual(r["all_matched"]["M4"]["wins"],1)
        self.assertEqual(r["label_mismatches"],0)
        self.assertEqual(r["signals"],1)

    def test_downward_label(self):
        r=m.compare_matched(self.candles(target=9),[self.record(direction="put")])
        self.assertEqual(r["all_matched"]["M4"]["wins"],1)

    def test_flat_legacy_loss(self):
        r=m.compare_matched(self.candles(target=10),[self.record(label="LOSS")])
        s=r["all_matched"]["M4"]
        self.assertEqual(s["flat"],1)
        self.assertEqual(s["losses"],0)
        self.assertEqual(s["legacy_pnl_83"],-1)
        self.assertIsNone(s["winrate"])

    def test_label_mismatch(self):
        with self.assertRaisesRegex(ValueError,"LEGACY_LABEL_MISMATCH"):
            m.compare_matched(self.candles(),[self.record(label="LOSS")])

    def test_gap(self):
        with self.assertRaisesRegex(ValueError,"MISSING_CONTIGUOUS_CANDLES"):
            m.compare_matched(self.candles()[1:],[self.record()])

    def test_missing_target(self):
        with self.assertRaisesRegex(ValueError,"MISSING_CONTIGUOUS_CANDLES"):
            m.compare_matched(self.candles()[:-1],[self.record()])

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SIGNAL_ID"):
            m.compare_matched(self.candles(),[self.record(),self.record()])

    def test_overlap_and_deterministic_tiebreak(self):
        rows=self.candles("B",9)+self.candles("A",12)
        records=[self.record("B",label="LOSS"),self.record("A")]
        r=m.compare_matched(rows,records)
        self.assertEqual(r["simultaneous_minutes"],1)
        self.assertEqual(r["nonoverlap_signals"],1)
        self.assertEqual(r["nonoverlap_matched"]["M4"]["wins"],1)
        self.assertEqual(r,m.compare_matched(rows,records[::-1]))

    def test_common_cohort(self):
        r=m.compare_matched(self.candles(),[self.record()])
        self.assertEqual(set(r["all_matched"]),set(m.MODELS)|{"M4"})
        self.assertTrue(all(s["n"]==1 for s in r["all_matched"].values()))

    def test_boundary(self):
        rows=self.candles()+[Candle("A",self.t+60,12,11,13,9,1)]
        last=dict(self.record(direction="put"),fecha_senal=str(self.t+60))
        with patch.object(m,"CORTE_DESARROLLO",self.t+120):
            report=m.compare_matched(rows,[self.record(),last])
        self.assertEqual(report["input_signals"],2)
        self.assertEqual(report["signals"],1)
        self.assertEqual(report["boundary_exclusion_count"],1)
        self.assertEqual(report["boundary_exclusions"][0]["maturity_ts"],self.t+120)

    def test_boundary_only_empty(self):
        with patch.object(m,"CORTE_DESARROLLO",self.t+60):
            with self.assertRaisesRegex(ValueError,"EMPTY_COHORT"):
                m.compare_matched(self.candles(),[self.record()])

    def test_boundary_still_checks_label(self):
        with patch.object(m,"CORTE_DESARROLLO",self.t+60):
            with self.assertRaisesRegex(ValueError,"LEGACY_LABEL_MISMATCH"):
                m.compare_matched(self.candles(),[self.record(label="LOSS")])

    def test_signal_at_cut_rejected(self):
        with patch.object(m,"CORTE_DESARROLLO",self.t):
            with self.assertRaisesRegex(ValueError,"INVALID_SIGNAL_ID"):
                m.compare_matched(self.candles(),[self.record()])

    def test_unexpected_state(self):
        row=self.record()
        row["estado_operacion"]="OPERADA_DIRECTA"
        with self.assertRaisesRegex(ValueError,"UNEXPECTED_NON_COLD_START_RECORD"):
            m.compare_matched(self.candles(),[row])

    def test_invalid_direction(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SIGNAL_ID"):
            m.compare_matched(self.candles(),[self.record(direction="BUY")])

    def test_empty_cohort(self):
        with self.assertRaisesRegex(ValueError,"EMPTY_COHORT"):
            m.compare_matched(self.candles(),[])

    def test_no_authorization(self):
        r=m.compare_matched(self.candles(),[self.record()])
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])


if __name__=="__main__":
    unittest.main()
