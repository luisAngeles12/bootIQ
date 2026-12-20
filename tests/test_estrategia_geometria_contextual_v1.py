import unittest
from estrategia_geometria_contextual_v1 import candidates, NAMES

def bar(i,o,c,l,h):
    return dict(**{"from":i*60},end=(i+1)*60,open=o,close=c,low=l,high=h)
def range_bars():
    return [bar(i,101,101,100,104 if i==10 else 102) for i in range(24)]
def mirror(rows):
    return [dict(v,open=200-v["open"],close=200-v["close"],low=200-v["high"],high=200-v["low"]) for v in rows]

class Tests(unittest.TestCase):
    def test_single_sweep_and_symmetry(self):
        rows=range_bars()
        rows[-1]=bar(23,100.1,100.9,98.8,101.1)
        self.assertEqual(candidates(rows,"RANGO")["GEO_RECHAZO_NIVEL"],"call")
        self.assertEqual(candidates(mirror(rows),"RANGO")["GEO_RECHAZO_NIVEL"],"put")
    def test_double_sweep_ambiguous(self):
        rows=range_bars()
        rows[-1]=bar(23,100.1,100.9,98.8,105)
        self.assertIsNone(candidates(rows,"RANGO")["GEO_RECHAZO_NIVEL"])
    def test_two_bar_recovery_only_closed_context(self):
        rows=range_bars();rows[-2]=bar(22,101,99.5,99,101.2)
        rows[-1]=bar(23,99.5,100.8,99.4,100.9)
        r=candidates(rows,"RANGO")
        self.assertEqual(r["GEO_FALSA_RUPTURA_2"],"call")
        self.assertEqual(r["GEO_BASE_UBICACION"],"call")
    def test_no_room_prevents_chasing(self):
        rows=range_bars();rows[-2]=bar(22,101,99.5,99,101.2)
        rows[-1]=bar(23,99.5,103.9,99.4,104)
        r=candidates(rows,"RANGO")
        self.assertIsNone(r["GEO_FALSA_RUPTURA_2"])
        self.assertIsNone(r["GEO_BASE_UBICACION"])
    def test_no_signal_on_gap_veto_or_short(self):
        rows=range_bars()
        for r in (candidates(rows[:-1],"RANGO"),candidates(rows,"CAOTICO"),
                  candidates(rows[:12]+rows[13:]+[bar(24,101,101,100,102)],"RANGO")):
            self.assertEqual(r,dict.fromkeys(NAMES))
    def test_bad_bar_rejected(self):
        rows=range_bars();rows[-1]["high"]=99
        self.assertEqual(candidates(rows,"RANGO"),dict.fromkeys(NAMES))
    def test_trend_pullback_and_symmetry(self):
        rows=[bar(i,100+i*.2,100+i*.2+.1,99+i*.2,101+i*.2) for i in range(24)]
        rows[-2]=bar(22,103,101.9,101.7,103.1)
        rows[-1]=bar(23,101.9,102.5,101.8,102.6)
        self.assertEqual(candidates(rows,"MIXTO")["GEO_PULLBACK_TENDENCIA"],"call")
        self.assertEqual(candidates(mirror(rows),"MIXTO")["GEO_PULLBACK_TENDENCIA"],"put")
