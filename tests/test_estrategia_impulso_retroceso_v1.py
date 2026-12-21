import unittest
from estrategia_impulso_retroceso_v1 import candidates,NAMES
from cribar_compresion_m1 import screen
from tests.test_estrategia_geometria_contextual_v1 import bar,mirror


def impulse(deep=False):
    prior=[bar(i,100+i*.2,100+i*.2+.1,99.6+i*.2,100.6+i*.2) for i in range(20)]
    if deep:
        pull=[bar(20,103.9,103,102.8,104.0),
              bar(21,103,102.5,102.1,103.2),
              bar(22,102.5,101.8,101.5,102.7)]
        trigger=bar(23,101.8,102.9,101.7,103.0)
    else:
        pull=[bar(20,103.9,103.6,103.4,104.0),
              bar(21,103.6,103.3,103.1,103.7),
              bar(22,103.3,103.0,102.8,103.4)]
        trigger=bar(23,103,103.6,102.9,103.7)
    return prior+pull+[trigger]


class ImpulseTests(unittest.TestCase):
    def test_shallow_and_mirror(self):
        r=candidates(impulse(),"MIXTO")
        self.assertEqual(r,dict(zip(NAMES,("call","call","call",None))))
        self.assertEqual(candidates(mirror(impulse()),"MIXTO"),dict(zip(NAMES,("put","put","put",None))))
    def test_deep_and_mirror(self):
        self.assertEqual(candidates(impulse(True),"MIXTO"),dict(zip(NAMES,("call","call",None,"call"))))
        self.assertEqual(candidates(mirror(impulse(True)),"MIXTO")[NAMES[3]],"put")
    def test_depth_undoes_impulse(self):
        h=impulse(True)
        h[-2]["low"]=99
        self.assertEqual(candidates(h,"MIXTO"),dict(zip(NAMES,("call",None,None,None))))
    def test_fresh_extreme_and_failed_confirmation(self):
        h=impulse();h[-4]["high"]=110
        self.assertIsNone(candidates(h,"MIXTO")[NAMES[1]])
        h=impulse();h[-1]["close"]=103.2
        self.assertIsNone(candidates(h,"MIXTO")[NAMES[1]])
    def test_weak_impulse_and_veto(self):
        h=impulse()
        for i in range(20): h[i]=bar(i,103.0,103.0,102.8,103.2)
        self.assertEqual(candidates(h,"MIXTO"),dict.fromkeys(NAMES))
        self.assertEqual(candidates(impulse(),"CAOTICO"),dict.fromkeys(NAMES))
        h=impulse();h[-1]["from"]+=60;h[-1]["end"]+=60
        self.assertEqual(candidates(h,"MIXTO"),dict.fromkeys(NAMES))
    def test_csv_no_target_lookahead_and_unchanged_families(self):
        rows=[dict(b,**{"from":b["from"]+600},end=b["end"]+600) for b in impulse()+[bar(24,103.6,104,103.5,104.1)]]
        old=screen(rows,"EURUSD-OTC",volatility=True)
        a=screen(rows,"EURUSD-OTC",impulse=True)
        self.assertEqual(old["families"],{n:v for n,v in a["families"].items() if n not in NAMES})
        self.assertEqual(a["families"][NAMES[1]]["signals"][0]["label"],"DIRECTIONAL_MATCH")
        rows[-1]["close"]=103.5
        b=screen(rows,"EURUSD-OTC",impulse=True)
        self.assertEqual(b["families"][NAMES[1]]["signals"][0]["label"],"DIRECTIONAL_MISMATCH")
        self.assertEqual(a["families"][NAMES[1]]["signals"][0]["direction"],b["families"][NAMES[1]]["signals"][0]["direction"])
