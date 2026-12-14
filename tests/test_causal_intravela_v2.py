"""Offline receipt provenance and sealed reconciliation regression tests."""
import unittest
from unittest.mock import patch
from auditar_minutos_intravela_v3 import reconstruir
from reconciliar_resultados_intravela_v2 import receipt_order, reconciliar

NS=10**9

def row(t):
    return dict(channel="candles-generated",asset="A",sequence=t+1,
                monotonic_ns=(t+1)*NS,receive_ns=(t+1)*NS,
                quality=dict(event_ns_candidate=(t+1)*NS),
                payload=dict(value=11,candles={"1":dict({"from":t},to=t+1,open=10,max=12,min=9)}))

class CausalTests(unittest.TestCase):
    def test_metadata_preserves_ohlc(self):
        rows=[row(t) for t in range(59,120)]
        base=reconstruir(rows)["A"]
        tagged=reconstruir(rows,receipt_metadata=True)["A"]
        self.assertEqual(len(base),1)
        self.assertEqual(tagged[0]["receipt_ready"],(120*NS,120))
        self.assertEqual(tagged[0]["first_second_observed"],(61*NS,61))
        self.assertEqual([{k:v for k,v in b.items() if k not in ("receipt_ready","first_second_observed")} for b in tagged],base)

    def test_missing_provenance(self):
        rows=[row(t) for t in range(59,120)]
        del rows[10]["receive_ns"]
        self.assertIsNone(reconstruir(rows,receipt_metadata=True)["A"][0]["receipt_ready"])

    def test_order(self):
        for ready,first,expected in [
            ((10,1),(11,2),"history_before_first_observation"),
            ((10,1),(10,2),"history_before_first_observation"),
            ((10,2),(10,1),"history_not_before_first_observation"),
            ((11,1),(10,2),"history_not_before_first_observation"),
            ((10,2),(11,1),"history_not_before_first_observation"),
            ((10,2),(10,2),"history_not_before_first_observation"),
            (None,(10,2),"missing_receipt")]:
            with self.subTest(ready=ready,first=first):
                self.assertEqual(receipt_order([dict(receipt_ready=ready)],dict(first_second_observed=first)),expected)

    def test_sealed_regime_and_counts(self):
        bars=[dict({"from":t*60},end=(t+1)*60,open=10,high=12,low=9,close=11,
                   receipt_ready=(t*60+59,t*60+59),first_second_observed=(t*60+1,t*60+1))
              for t in range(26)]
        m=dict(session="s",capture_state="COMPLETE",authorizes_trades=False,authorizes_learning=False)
        with patch("reconciliar_resultados_intravela_v2.construir_velas",return_value=(m,{"A":bars})), patch("reconciliar_resultados_intravela_v2.diagnosticar_contexto",side_effect=[{"estado":"SUCIO"},{"estado":"RANGO"}]):
            r=reconciliar("unused")
        self.assertEqual(r["coverage"],dict(contiguous_windows=2,blocked_regime=1,blocked_causal_unverified=1))
        self.assertEqual(r["receipt_diagnostics"]["history_before_first_observation"],2)
        self.assertEqual(r["evaluation_status"],"BLOCKED_CAUSAL_UNVERIFIED")
        self.assertTrue(all(v["WR"] is None for v in r["totals"].values()))

    def test_quote_metadata_preserves_ohlc(self):
        rows=[row(t) for t in range(59,120)]
        tagged=reconstruir(rows,quote_metadata=True)["A"][0]
        self.assertEqual(tagged["entry_observation"]["value"],11)
        self.assertEqual(tagged["close_observation"]["value"],11)
        self.assertEqual(tagged["entry_observation"]["sequence"],61)
        self.assertEqual(tagged["close_observation"]["sequence"],120)
        base=reconstruir(rows)["A"][0]
        self.assertEqual({k:tagged[k] for k in base},base)

    def test_quote_comparison_and_order(self):
        from reconciliar_resultados_intravela_v2 import quote_diagnostics
        def q(v,event,seq):
            return dict(value=v,event_ns=event,monotonic_ns=seq,sequence=seq,receive_ns=event)
        current=[dict(receipt_ready=(1,1))]
        outcome=dict({"from":60},end=120,open=10,close=11,
                     first_second_observed=(2,2),entry_observation=q(12,61*NS,2),
                     close_observation=q(11,120*NS,3))
        status,detail=quote_diagnostics(current,outcome)
        self.assertEqual(status,"observed_reference_only")
        self.assertFalse(detail["opening_matches"])
        self.assertTrue(detail["direction_changed"])
        outcome["entry_observation"]["value"]=10
        self.assertTrue(quote_diagnostics(current,outcome)[1]["opening_matches"])
        outcome["close_observation"]["sequence"]=1
        self.assertEqual(quote_diagnostics(current,outcome)[0],"invalid_quote_order")
        outcome["close_observation"]=None
        self.assertEqual(quote_diagnostics(current,outcome)[0],"missing_quote")
        self.assertEqual(quote_diagnostics([dict(receipt_ready=(3,3))],outcome)[0],"history_unverified")

if __name__=="__main__":
    unittest.main()
