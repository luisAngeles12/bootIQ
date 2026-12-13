"""Regression tests for offline boundary reconstruction; no broker access."""
import unittest
from auditar_minutos_intravela_v3 import reconstruir, cobertura

ASSET = "SYNTHETIC"
NS = 10**9

def row(t, offset=NS, mono=None, o=10, h=12, l=9, z=11, **quality):
    return {
        "channel": "candles-generated", "asset": ASSET,
        "monotonic_ns": t*NS+offset if mono is None else mono,
        "quality": {"event_ns_candidate": t*NS+offset, **quality},
        "payload": {"candles": {"1": {"from": t, "to": t+1,
            "open": o, "max": h, "min": l}}, "value": z},
    }

def fixture():
    return [row(59)] + [row(t) for t in range(60,120)]

def bars(rows):
    return reconstruir(rows).get(ASSET, [])

class BoundaryTests(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(len(bars(fixture())), 1)
        self.assertEqual(bars(fixture())[0]["close"], 11)

    def test_delayed(self):
        rows=fixture()
        rows[-1]=row(119,NS+5_000_000)
        self.assertEqual(len(bars(rows)),1)

    def test_too_late(self):
        rows=fixture()
        rows[10]=row(69,2*NS)
        self.assertEqual(bars(rows),[])

    def test_invalid_ohlc(self):
        rows=fixture()
        rows[10]=row(69,z=13)
        self.assertEqual(bars(rows),[])

    def test_conflicting_boundary(self):
        self.assertEqual(bars(fixture()+[row(69,NS+1,z=12)]),[])

    def test_late_intrasecond(self):
        self.assertEqual(bars(fixture()+[row(69,NS//2,mono=71*NS)]),[])

    def test_missing_second(self):
        rows=fixture()
        del rows[10]
        self.assertEqual(bars(rows),[])

    def test_missing_boundary(self):
        rows=fixture()
        rows[10]=row(69,NS//2)
        self.assertEqual(bars(rows),[])

    def test_quality_flag(self):
        rows=fixture()
        rows[10]=row(69,duplicate_in_cache=True)
        self.assertEqual(bars(rows),[])

    def test_consistent_intrasecond(self):
        result=bars(fixture()+[row(69,NS//2,h=11,z=10)])
        self.assertEqual(len(result),1)

    def test_discontinuous_minutes(self):
        rows=fixture()+[row(t) for t in range(180,240)]
        self.assertEqual(cobertura(bars(rows)),
            {"minutos":2,"max_contiguos":1,"ventanas_24_mas_1":0})

    def tied_rows(self, sequence):
        rows=fixture()
        rows[10]["sequence"]=100
        previous=row(69,NS//2,mono=70*NS,h=11,z=10)
        if sequence is not None:
            previous["sequence"]=sequence
        return rows+[previous]

    def test_tie_previous_sequence(self):
        self.assertEqual(len(bars(self.tied_rows(99))),1)

    def test_tie_later_sequence(self):
        self.assertEqual(bars(self.tied_rows(101)),[])

    def test_tie_equal_sequence(self):
        self.assertEqual(bars(self.tied_rows(100)),[])

    def test_tie_missing_sequence(self):
        self.assertEqual(bars(self.tied_rows(None)),[])

    def test_tie_invalid_sequence(self):
        for seq in (0,-1,True,"99"):
            self.assertEqual(bars(self.tied_rows(seq)),[])

    def test_tie_inconsistent_price(self):
        rows=self.tied_rows(99)
        rows[-1]["payload"]["candles"]["1"]["max"]=13
        self.assertEqual(bars(rows),[])

    def test_identical_boundary_prices_distinct_sequences(self):
        rows=fixture()
        rows[10]["sequence"]=100
        duplicate=row(69)
        duplicate["sequence"]=101
        self.assertEqual(len(bars(rows+[duplicate])),1)

if __name__ == "__main__":
    unittest.main()
