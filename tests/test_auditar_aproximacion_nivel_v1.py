import unittest
from auditar_aproximacion_nivel_v1 import detect,NAMES,m1

def history(closes):
    # Fixed reference support=90, resistance=110, median range=4.
    seq=[100]*17+[102]+closes
    out=[]
    for i,c in enumerate(seq):
        lo,hi=c-2,c+2
        if i==0:lo=90
        if i==1:hi=110
        out.append({"from":600+60*i,"end":660+60*i,"open":c,"close":c,"low":lo,"high":hi})
    return out

def mirror(rows):
    return [dict(r,open=200-r["open"],close=200-r["close"],low=200-r["high"],high=200-r["low"]) for r in rows]

class Tests(unittest.TestCase):
    def test_acceleration(self):
        h=history([103,104,104,105,107,109])
        self.assertEqual(detect(h,"MIXTO"),(NAMES[0],"call"))
        self.assertEqual(detect(mirror(h),"MIXTO"),(NAMES[0],"put"))
    def test_deceleration(self):
        h=history([104,106,107,108,108,109])
        self.assertEqual(detect(h,"MIXTO"),(NAMES[1],"put"))
        self.assertEqual(detect(mirror(h),"MIXTO"),(NAMES[1],"call"))
    def test_level_not_moved_by_approach_wicks(self):
        h=history([103,104,104,105,107,109]); h[-1]["high"]=120
        self.assertEqual(detect(h,"MIXTO"),(NAMES[0],"call"))
    def test_tie_and_outside_and_distance(self):
        self.assertIsNone(detect(history([103,104,105,106,107,108]),"MIXTO"))
        self.assertIsNone(detect(history([103,104,104,105,107,111]),"MIXTO"))
        self.assertIsNone(detect(history([103,104,104,105,106,107]),"MIXTO"))
    def test_bad_input(self):
        h=history([103,104,104,105,107,109])
        self.assertIsNone(detect(h[:-1],"MIXTO"))
        self.assertIsNone(detect(h,"CAOTICO"))
        h[-1]["from"]+=60
        self.assertIsNone(detect(h,"MIXTO"))
    def test_target_cannot_change_signal(self):
        h=history([103,104,104,105,107,109])
        # Last history range is made typical to maintain existing regime veto.
        t={"from":h[-1]["end"],"end":h[-1]["end"]+60,"open":109,"close":110,"low":108,"high":110}
        s=dict(archive="a",member="a.csv",asset="EURUSD-OTC",sha256="x",bars=h+[t])
        w=m1([s])["all"][NAMES[0]]
        s["bars"]=h+[dict(t,close=108)]
        l=m1([s])["all"][NAMES[0]]
        self.assertEqual(w["outcomes"]["candidates"],1)
        self.assertEqual(l["outcomes"]["candidates"],1)
        self.assertEqual(w["outcomes"]["DIRECTIONAL_MATCH"],1)
        self.assertEqual(l["outcomes"]["DIRECTIONAL_MISMATCH"],1)
