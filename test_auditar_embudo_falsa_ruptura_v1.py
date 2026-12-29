import unittest
from auditar_embudo_falsa_ruptura_v1 import funnel
def row(a,m,regime="MIXTO",strict=True):
    return dict(asset=a,minute=m,regime=regime,strict=strict)
class TestFunnel(unittest.TestCase):
    def test_collision_before_regime(self):
        d=funnel([row("A",1),row("B",1,"RANGO"),row("A",2,"RANGO"),row("A",3,strict=False),row("A",4)],100)
        self.assertEqual((d["raw"],d["unique_minute_upper_bound"],d["removed_collisions"],d["removed_nonmixed"],d["removed_receipt"],d["after_strict_receipt"]),(5,4,2,1,1,1))
    def test_no_candidates(self):
        self.assertEqual(funnel([],100)["coverage"],0)
    def test_duplicate(self):
        with self.assertRaises(ValueError):funnel([row("A",1),row("A",1)],3)
    def test_denominator(self):
        with self.assertRaises(ValueError):funnel([row("A",1)],0)
if __name__=="__main__":unittest.main()
