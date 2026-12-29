import unittest
from auditar_aporte_barrido_v1 import pair_rows,summarize,identity,classify
from unittest.mock import patch

def r(minute,source="s",asset="X",direction="call",drift=1,strict=True):
    return dict(minute=minute*60,source=source,asset=asset,direction=direction,drift=drift,strict=strict,regime="MIXTO")

class TestAblation(unittest.TestCase):
    def test_prior_latest_no_reuse(self):
        refs=[r(5),r(6),r(7)]
        controls=[r(2),r(4),r(8)]
        p,m=pair_rows(refs,controls)
        self.assertEqual([(a["minute"],b["minute"]) for a,b in p],[(300,240),(360,120)])
        self.assertEqual(m,[r(7)])
    def test_exact_stratum_and_strict(self):
        controls=[r(1,source="t"),r(2,asset="Y"),r(3,direction="put"),r(4,drift=-1),r(5,strict=False)]
        self.assertEqual(pair_rows([r(6)],controls),([], [r(6)]))
    def test_never_same_minute(self):
        self.assertEqual(pair_rows([r(4)],[r(4,asset="Y")]),([], [r(4)]))
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):pair_rows([r(2)],[r(2)])
    def test_paired_outcomes(self):
        refs=[r(3),r(6)];ctrl=[r(1),r(4)]
        out={identity(x):"DIRECTIONAL_MATCH" for x in refs+ctrl}
        out[identity(ctrl[0])]="DIRECTIONAL_MISMATCH"
        d=summarize(refs,ctrl,out)
        self.assertEqual((d["both_match"],d["reference_only"],d["paired_difference"]),(1,1,.5))
    def test_no_controls(self):
        ref=[r(1)];d=summarize(ref,[],{identity(ref[0]):"FLAT"})
        self.assertIsNone(d["paired_difference"]);self.assertEqual(d["unmatched_reference"]["n"],1)
    def test_invalid_history(self):
        self.assertEqual(classify([]),(None,None,None,None))
    @patch("auditar_aporte_barrido_v1.diagnosticar_contexto",return_value={"estado":"MIXTO"})
    def test_geometry_control_vs_sweep(self,_):
        h=[dict({"from":i*60},end=(i+1)*60,open=10.5,close=10.5,low=10.,high=11.) for i in range(24)]
        h[3].update(low=9.5,high=11.5);h[4].update(low=9.5,high=11.5)
        h[-2].update(open=10.3,close=10.2,low=10.0,high=10.5)
        h[-1].update(open=10.2,close=10.4,low=10.1,high=10.6)
        self.assertEqual(classify(h)[1:3],(None,"call"))
        h[-2]["low"]=9.4
        self.assertEqual(classify(h)[1:3],("call",None))

if __name__=="__main__":unittest.main()
