import copy
import unittest
from auditar_rechazo_tercios_v1 import detect,strict_unique,label_summary,LABELS,replay

def history(last=None):
    rows=[]
    for k in range(23):
        base=100+k%5
        rows.append(dict({"from":60*k},end=60*(k+1),open=base+.25,high=base+1,low=base,close=base+.75))
    rows.append(dict({"from":23*60},end=24*60,open=100.4,high=101.8,low=100.1,close=101.5))
    if last:rows[-1].update(last)
    return rows

class ThirdsTest(unittest.TestCase):
    def test_support(self):
        self.assertEqual(detect(history(),"RANGO"),"call")
    def test_resistance(self):
        self.assertEqual(detect(history(dict(open=104.6,high=104.9,low=103.2,close=103.5)),"MIXTO"),"put")
    def test_double_touch(self):
        self.assertIsNone(detect(history(dict(high=105,low=100)),"MIXTO"))
    def test_trend_rejected(self):
        self.assertIsNone(detect(history(),"TENDENCIA_ALCISTA"))
    def test_close_outside_range(self):
        self.assertIsNone(detect(history(dict(open=99.2,low=99,close=99.8,high=100.3)),"RANGO"))
    def test_gap(self):
        h=history();h[3]["from"]+=60
        self.assertIsNone(detect(h,"MIXTO"))
    def test_same_signal_no_target(self):
        h=history();before=copy.deepcopy(h);detect(h,"RANGO");self.assertEqual(before,h)
        self.assertIsNone(detect(h+[h[-1]],"RANGO"))
    def test_veto_before_filter(self):
        a=dict(minute=60,strict=True,regime="MIXTO",label=LABELS[0])
        b=dict(minute=60,strict=False,regime="RANGO",label=LABELS[1])
        c=dict(minute=120,strict=True,regime="MIXTO",label=LABELS[2])
        self.assertEqual(strict_unique([a,b,c],["MIXTO"]),[c])
    def test_flat_and_unverified_not_win(self):
        r=label_summary([dict(label=k) for k in LABELS],40)
        self.assertEqual(r["rate"],.25)
        self.assertEqual(r["coverage"],.1)
        self.assertEqual(r["hypothetical_pnl_075"],-2.25)
    def test_unrecognized_capture_rejected(self):
        with self.assertRaisesRegex(ValueError,"ONLY_DECLARED_CONSUMED_DEVELOPMENT_SOURCES"):
            replay("not_a_capture","0"*64)
if __name__=="__main__":unittest.main()
