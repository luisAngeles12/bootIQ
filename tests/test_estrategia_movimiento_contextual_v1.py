import unittest
from estrategia_movimiento_contextual_v1 import candidates,NAMES
from tests.test_estrategia_geometria_contextual_v1 import bar,mirror

def base():
    return [bar(i,100+i*.05,100.1+i*.05,99.5+i*.05,101.5+i*.05) for i in range(20)]
def compression():
    return base()+[bar(20,101,101.2,100.8,101.5),bar(21,101.2,101.3,100.9,101.6),
                   bar(22,101.3,101.4,101,101.7),bar(23,101.4,102.2,101.3,102.3)]
def exhaustion():
    return base()+[bar(20,101.1,102,101,102.1),bar(21,102,103,101.9,103.2),
                   bar(22,103,104,102.9,104.2),bar(23,104.1,103,102.8,104.5)]

class Tests(unittest.TestCase):
    def test_compression_breakout_and_mirror(self):
        r=candidates(compression(),"MIXTO")
        self.assertEqual(r["MOV_COMPRESION_RUPTURA"],"call")
        self.assertEqual(r["MOV_COMPRESION_ALINEADA"],"call")
        self.assertEqual(candidates(mirror(compression()),"MIXTO")["MOV_COMPRESION_ALINEADA"],"put")
    def test_compression_no_break_without_close(self):
        rows=compression();rows[-1]=bar(23,101.4,101.6,101.3,102.3)
        self.assertIsNone(candidates(rows,"MIXTO")["MOV_COMPRESION_RUPTURA"])
    def test_two_sided_break_ambiguous(self):
        rows=compression();rows[-1]["low"]=100
        self.assertIsNone(candidates(rows,"MIXTO")["MOV_COMPRESION_RUPTURA"])
    def test_exhaustion_new_extreme_and_mirror(self):
        r=candidates(exhaustion(),"MIXTO")
        self.assertEqual(r["MOV_AGOTAMIENTO"],"put")
        self.assertEqual(r["MOV_AGOTAMIENTO_ZONA"],"put")
        self.assertEqual(candidates(mirror(exhaustion()),"MIXTO")["MOV_AGOTAMIENTO_ZONA"],"call")
    def test_exhaustion_no_reversal_on_shallow_close(self):
        rows=exhaustion();rows[-1]=bar(23,104.1,103.9,103.8,104.5)
        self.assertIsNone(candidates(rows,"MIXTO")["MOV_AGOTAMIENTO"])
    def test_invalid_history_or_veto(self):
        rows=compression()
        for r in (candidates(rows[:-1],"MIXTO"),candidates(rows,"CAOTICO"),candidates(rows,"UNKNOWN"),
                  candidates(rows[:10]+rows[11:]+[bar(24,101,101,100,102)],"MIXTO")):
            self.assertEqual(r,dict.fromkeys(NAMES))
    def test_oversized_trigger_not_used(self):
        rows=compression();rows[-1]=bar(23,101.4,108,101.3,109)
        self.assertEqual(candidates(rows,"MIXTO"),dict.fromkeys(NAMES))
