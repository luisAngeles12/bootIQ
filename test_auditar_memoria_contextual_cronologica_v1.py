import unittest
from auditar_memoria_contextual_cronologica_v1 import fit,predict,split,evaluate
def rows(n,label="DIRECTIONAL_MATCH",k=("x",)):
    return [dict(asset="synthetic",minute=i*60,key=k,label=label) for i in range(n)]
class TestMemory(unittest.TestCase):
    def test_support(self):
        self.assertIsNone(predict(fit(rows(49)),("x",)))
    def test_flat_denominator(self):
        c=fit(rows(30)+rows(20,"FLAT"));self.assertEqual(predict(c,("x",)),("call",31/52))
    def test_tie(self):
        self.assertIsNone(predict(fit(rows(30)+rows(30,"DIRECTIONAL_MISMATCH")),("x",)))
    def test_put(self):
        self.assertEqual(predict(fit(rows(50,"DIRECTIONAL_MISMATCH")),("x",)),("put",51/52))
    def test_split_purge(self):
        g,b=split(rows(1000));self.assertEqual(len(g["TRAIN"]),600)
        self.assertEqual(b["purged"],48)
        self.assertGreaterEqual(min(r["minute"] for r in g["LATER_1"])-max(r["minute"] for r in g["TRAIN"]),25*60)
    def test_same_minute_not_split(self):
        g,b=split(rows(1000)*2);self.assertEqual(len(g["TRAIN"]),1200)
    def test_collision(self):
        c=fit(rows(50));r=evaluate(rows(2)*2,c);self.assertEqual(r["unique"]["candidates"],0)
    def test_frozen(self):
        c=fit(rows(50));r=evaluate(rows(20,"DIRECTIONAL_MISMATCH"),c)
        self.assertEqual(r["unique"]["DIRECTIONAL_MATCH"],0)
        self.assertEqual(predict(c,("x",)),("call",51/52))
if __name__=="__main__":unittest.main()
