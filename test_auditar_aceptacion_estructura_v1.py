import copy
import unittest
from auditar_aceptacion_estructura_v1 import detect,ACCEPT,REJECT,orient
from preparar_ventanas_desarrollo_v1 import verify_pair,encode,digest,FLAGS
from auditar_rechazo_tercios_v1 import KNOWN
from contrastar_aceptacion_estructura_m1_v1 import screen

def fixture():
    h=[]
    for i in range(22):
        h.append(dict({"from":i*60},end=(i+1)*60,open=101,high=102,low=100,close=100.5 if i%2==0 else 101.5))
    h.append(dict({"from":1320},end=1380,open=101.5,high=103.2,low=101,close=103))
    h.append(dict({"from":1380},end=1440,open=103,high=104,low=102.6,close=103.5))
    return h

class StructureTest(unittest.TestCase):
    def test_accept(self):self.assertEqual(detect(fixture()),(ACCEPT,"call","RANGO"))
    def test_reject(self):
        h=fixture();h[-1].update(low=100.8,close=101.5)
        self.assertEqual(detect(h),(REJECT,"put","RANGO"))
    def test_downward(self):
        h=fixture();h[-2].update(open=100.5,high=101,low=98.8,close=99)
        h[-1].update(open=99,high=99.4,low=98,close=98.5)
        self.assertEqual(detect(h),(ACCEPT,"put","RANGO"))
    def test_exact_level_abstains(self):
        h=fixture();h[-1].update(low=101,close=102)
        self.assertIsNone(detect(h))
    def test_opposite_sweep_abstains(self):
        h=fixture();h[-1]["low"]=99.9;self.assertIsNone(detect(h))
    def test_no_initial_close_breakout(self):
        h=fixture();h[-2]["close"]=101.9;self.assertIsNone(detect(h))
    def test_gap_rejects(self):
        h=fixture();h[3]["from"]+=1;self.assertIsNone(detect(h))
    def test_label_orientation(self):
        self.assertEqual(orient("DIRECTIONAL_MATCH","put"),"DIRECTIONAL_MISMATCH")
        self.assertEqual(orient("FLAT","put"),"FLAT")
    def test_no_target_data_required(self):
        h=fixture();old=copy.deepcopy(h);detect(h);self.assertEqual(old,h);self.assertIsNone(detect(h+[h[-1]]))
    def test_history_gap_in_m1(self):
        h=fixture();h.append(dict(h[-1],**{"from":1500,"end":1560}))
        self.assertEqual(screen(dict(bars=h,asset="EURUSD-OTC",archive="a")),([],[],0))

class CacheTest(unittest.TestCase):
    def setUp(self):
        sha,session=next(iter(KNOWN.items()))
        row=dict(asset="EURUSD-OTC",minute=1440,sequence=1,strict=True,history=fixture())
        self.f=dict(kind="DEVELOPMENT_CAUSAL_FEATURES_V1",**FLAGS,session=session,manifest_sha256=sha,coverage={"windows":1},windows=[row])
        self.o=dict(kind="DEVELOPMENT_DIRECTIONAL_OUTCOMES_V1",**FLAGS,session=session,manifest_sha256=sha,
                    features_sha256=digest(encode(self.f)),budget_ms=100,windows=[dict(asset=row["asset"],minute=1440,sequence=1,call_label="FLAT")])
    def test_cache_binding(self):
        f,b=verify_pair(encode(self.f),encode(self.o))
        self.assertEqual(len(b),1)
        self.assertTrue(f["evaluation_sealed"])
    def test_feature_tamper(self):
        self.f["windows"][0]["history"][-1]["close"]+=.1
        with self.assertRaisesRegex(ValueError,"FEATURE_DIGEST_MISMATCH"):verify_pair(encode(self.f),encode(self.o))
    def test_future_feature_rejects_even_rehashed(self):
        self.f["windows"][0]["history"][-1]["end"]+=60;self.o["features_sha256"]=digest(encode(self.f))
        with self.assertRaisesRegex(ValueError,"FEATURE_TARGET_OVERLAP_OR_SCHEMA"):verify_pair(encode(self.f),encode(self.o))
    def test_duplicate_label(self):
        self.o["windows"].append(copy.deepcopy(self.o["windows"][0]))
        with self.assertRaisesRegex(ValueError,"CACHE_WINDOW_MISMATCH"):verify_pair(encode(self.f),encode(self.o))
    def test_unsafe_flag(self):
        self.f["authorizes_trades"]=True
        with self.assertRaisesRegex(ValueError,"UNSAFE_CACHE"):verify_pair(encode(self.f),encode(self.o))

if __name__=="__main__":unittest.main()
