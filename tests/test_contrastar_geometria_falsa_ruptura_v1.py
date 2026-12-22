import unittest
from contrastar_geometria_falsa_ruptura_v1 import describe,cohorts,FEATURES


def row(regime,n):
    return dict(regime=regime,geometry={k:n for k in FEATURES})


class Tests(unittest.TestCase):
    def test_empty_and_single(self):
        self.assertIsNone(describe([])["room"]["median"])
        self.assertIsNone(describe([row("MIXTO",1)])["room"]["quartiles"])

    def test_distribution(self):
        r=describe([row("MIXTO",i) for i in range(1,6)])["room"]
        self.assertEqual(r["median"],3)
        self.assertEqual(r["quartiles"],[2,3,4])

    def test_cohorts_separate(self):
        r=cohorts([row("MIXTO",4),row("RANGO",2)])
        self.assertEqual(r["MIXTO"]["room"]["median"],4)
        self.assertEqual(r["RANGO"]["room"]["median"],2)

if __name__=="__main__":unittest.main()
