import unittest
from estrategia_geometria_contextual_v2 import tested_level, approach, confirmed_sweep, refinements, NAMES
from tests.test_estrategia_geometria_contextual_v1 import bar, range_bars, mirror

class Tests(unittest.TestCase):
    def test_distinct_touches_not_adjacent(self):
        rows=[bar(i,101,101,100.8,102) for i in range(10)]
        rows[1]["low"]=100;rows[2]["low"]=100.1
        self.assertFalse(tested_level(rows,"call",100,102,1))
        rows[5]["low"]=100.2
        self.assertTrue(tested_level(rows,"call",100,102,1))
        self.assertTrue(tested_level(mirror(rows),"put",98,100,1))
    def test_approach_symmetric(self):
        rows=[bar(i,v,v,v-.1,v+.1) for i,v in enumerate([103,102.5,102.6,102])]
        self.assertTrue(approach(rows,"call",1))
        self.assertFalse(approach(rows,"put",1))
        self.assertTrue(approach(mirror(rows),"put",1))
    def test_approach_flat_not_momentum(self):
        self.assertFalse(approach([bar(i,101,101,100,102) for i in range(4)],"call",1))
    def test_confirmed_wick_and_midpoint(self):
        pen=bar(22,100.2,100.4,98,101)
        q=bar(23,100.4,100.9,100.3,101)
        self.assertTrue(confirmed_sweep(pen,q,"call",100,104))
        self.assertTrue(confirmed_sweep(*mirror([pen,q]),"put",96,100))
        self.assertFalse(confirmed_sweep(pen,dict(q,high=105),"call",100,104))
        self.assertFalse(confirmed_sweep(bar(22,101,98.2,98,101),q,"call",100,104))
    def test_never_creates_direction_without_v1(self):
        rows=range_bars()
        self.assertEqual(refinements(rows,"RANGO"),dict.fromkeys(NAMES))
        self.assertEqual(refinements(rows[:-1],"RANGO"),dict.fromkeys(NAMES))
        self.assertEqual(refinements(rows,"CAOTICO"),dict.fromkeys(NAMES))
    def test_tested_rejection_mirrored(self):
        rows=range_bars();rows[-1]=bar(23,100.1,100.9,98.8,101.1)
        self.assertEqual(refinements(rows,"RANGO")["GEO_RECHAZO_TESTADO"],"call")
        self.assertEqual(refinements(mirror(rows),"RANGO")["GEO_RECHAZO_TESTADO"],"put")
