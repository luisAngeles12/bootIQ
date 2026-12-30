import unittest
from auditar_trayectoria_preentrada_v1 import seconds_path,directions

def fixture():
    vals=[(1.,2.,1.,1.5)]*30+[(1.5,2.,1.,1.2)]*30
    groups={i:[((i+1)*10**9,i+1,i+1,*v)] for i,v in enumerate(vals)}
    return groups,dict({"from":0},end=60,open=1.,high=2.,low=1.,close=1.2)

class TestPath(unittest.TestCase):
    def test_paired_disagree(self):
        g,b=fixture();self.assertEqual(directions(seconds_path(g,b,61,61)),(1,-1))
    def test_receipt_equality_rejects(self):
        g,b=fixture();self.assertIsNone(seconds_path(g,b,61,60))
    def test_entry_sequence_excluded(self):
        g,b=fixture();self.assertIsNone(seconds_path(g,b,60,61))
    def test_missing_second(self):
        g,b=fixture();del g[5];self.assertIsNone(seconds_path(g,b,61,61))
    def test_conflict(self):
        g,b=fixture();g[0].append((10**9,2,2,1.,2.,1.,1.6));self.assertIsNone(seconds_path(g,b,61,61))
    def test_late_conflict_ignored(self):
        g,b=fixture();g[0].append((10**9,62,62,1.,2.,1.,1.6));self.assertIsNotNone(seconds_path(g,b,61,61))
    def test_geometry_mismatch(self):
        g,b=fixture();b["close"]=1.1;self.assertIsNone(seconds_path(g,b,61,61))
    def test_flat(self):
        self.assertEqual(directions([(1.,1.,1.,1.)]*60),(0,0))
if __name__=="__main__":unittest.main()
