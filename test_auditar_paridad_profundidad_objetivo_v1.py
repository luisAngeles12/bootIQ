import unittest
from auditar_paridad_profundidad_objetivo_v1 import windows,compare
def bars(n):
    return [dict({"from":(i+1)*60},open=1.,close=2.) for i in range(n)]
class TestParity(unittest.TestCase):
    def test_depth(self):
        w=list(windows(bars(185)));self.assertEqual(len(w),161);self.assertEqual(sum(x[1] for x in w),4)
    def test_gap(self):
        b=bars(185);del b[100];self.assertEqual(sum(x[1] for x in windows(b)),0)
    def test_unsorted(self):
        with self.assertRaises(ValueError):list(windows(bars(3)[::-1]))
    def test_matched_reversal_and_flat(self):
        b=bars(26);f=dict(coverage={"windows":2},windows=[dict(asset="a",minute=x["from"],sequence=i,strict=True) for i,x in enumerate(b[-2:])])
        o={("a",b[-2]["from"],0):{"call_label":"DIRECTIONAL_MISMATCH"},("a",b[-1]["from"],1):{"call_label":"FLAT"}}
        r=compare({"a":b},f,o)["strict_24"]
        self.assertEqual((r["opposite"],r["both_directional"],r["different_any"]),(1,1,2))
if __name__=="__main__":unittest.main()
