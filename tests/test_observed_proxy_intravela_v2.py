"""Offline regression of explicit observed directional proxy."""
import unittest
from unittest.mock import patch
from reconciliar_resultados_intravela_v2 import reconciliar

MODULE="reconciliar_resultados_intravela_v2"
NS=10**9

def fixture(entry=12,close=11):
    bars=[]
    for i in range(25):
        t=i*60
        a=t+1
        b=t+60
        def quote(value,event,seq):
            return dict(value=value,event_ns=event,monotonic_ns=seq,sequence=seq,receive_ns=event)
        bars.append(dict({"from":t},end=t+60,open=10,high=13,low=9,close=close,
                         receipt_ready=(b,b),first_second_observed=(a,a),
                         entry_observation=quote(entry,(t+1)*NS,a),
                         close_observation=quote(close,(t+60)*NS,b)))
    return bars

def result(direction):
    return dict(direccion=direction,razon="TEST",operable=False)

class ProxyTests(unittest.TestCase):
    def evaluate(self, bars, regime="RANGO", enabled=True, directions=("call","put",None)):
        m=dict(session="s",capture_state="COMPLETE",authorizes_trades=False,authorizes_learning=False)
        with patch(MODULE+".construir_velas",return_value=(m,{"A":bars})), patch(MODULE+".diagnosticar_contexto",return_value={"estado":regime}), patch(MODULE+".rechazo_zona",return_value=result(directions[0])) as base, patch(MODULE+".rechazo_mecha",return_value=result(directions[1])) as v1, patch(MODULE+".rechazo_mecha_v2",return_value=result(directions[2])) as v2:
            report=reconciliar("unused",observed_proxy=enabled)
            for mock in (base,v1,v2):
                if report["proxy_windows"]:
                    history=mock.call_args.args[0]
                    self.assertEqual(len(history),24)
                    self.assertEqual(history[-1]["end"],bars[-1]["from"])
                    self.assertEqual(set(history[-1]),{"from","end","open","high","low","close"})
                else:
                    mock.assert_not_called()
        return report

    def test_observed_price_not_historical_open(self):
        r=self.evaluate(fixture())
        self.assertEqual(r["proxy_windows"],1)
        self.assertEqual(r["totals"]["BASE"]["LOSS"],1)
        self.assertEqual(r["totals"]["MECHA_V1"]["WIN"],1)
        self.assertEqual(r["detector_diagnostics"]["MECHA_V2"]["no_signal"],1)
        self.assertEqual(r["directions"]["BASE:call"]["LOSS"],1)
        self.assertEqual(r["assets"]["BASE:A"]["LOSS"],1)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])

    def test_flat(self):
        r=self.evaluate(fixture(entry=11))
        self.assertEqual(r["totals"]["BASE"]["FLAT"],1)
        self.assertIsNone(r["totals"]["BASE"]["WR"])

    def test_default_sealed(self):
        r=self.evaluate(fixture(),enabled=False)
        self.assertEqual(r["proxy_windows"],0)
        self.assertEqual(r["evaluation_status"],"BLOCKED_CAUSAL_UNVERIFIED")

    def test_veto(self):
        for regime in ("SUCIO","CAOTICO"):
            r=self.evaluate(fixture(),regime=regime)
            self.assertEqual(r["proxy_windows"],0)
            self.assertEqual(r["coverage"]["blocked_regime"],1)

    def test_missing_quote(self):
        bars=fixture()
        bars[-1]["entry_observation"]=None
        r=self.evaluate(bars)
        self.assertEqual(r["proxy_windows"],0)
        self.assertEqual(r["quote_diagnostics"]["missing_quote"],1)

    def test_gap(self):
        bars=fixture()
        bars[-1]["from"]+=60
        r=self.evaluate(bars)
        self.assertEqual(r["proxy_windows"],0)
        self.assertEqual(r["coverage"]["contiguous_windows"],0)

if __name__=="__main__":
    unittest.main()
