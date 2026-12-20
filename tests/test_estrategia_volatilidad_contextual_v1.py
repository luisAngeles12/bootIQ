import unittest
from estrategia_volatilidad_contextual_v1 import contrasts,NAMES
from cribar_compresion_m1 import screen
from tests.test_estrategia_geometria_contextual_v1 import bar,mirror,range_bars
from tests.test_estrategia_movimiento_contextual_v1 import compression
from tests.test_cribar_compresion_m1 import data


class VolatilityTests(unittest.TestCase):
    def test_compression_space_and_extreme_are_distinct(self):
        rows=compression()
        rows[10]["high"]=106
        r,f=contrasts(rows,"MIXTO")
        self.assertEqual(r[NAMES[0]],"call")
        self.assertIsNone(r[NAMES[1]])
        self.assertGreaterEqual(f["MOV_COMPRESION_ALINEADA"]["room"],1)
        rows[10]["high"]=101.9
        rows[-1]=bar(23,101.4,103,101.3,103.1)
        r,f=contrasts(rows,"MIXTO")
        self.assertEqual(r[NAMES[1]],"call")
        self.assertIsNone(r[NAMES[0]])
        self.assertEqual(contrasts(mirror(rows),"MIXTO")[0][NAMES[1]],"put")

    def test_rejection_partition_and_symmetry(self):
        rows=range_bars()
        rows[-1]=bar(23,100.1,100.9,98.8,101.1)
        r,f=contrasts(rows,"RANGO")
        self.assertEqual(r[NAMES[2]],"call")
        self.assertIsNone(r[NAMES[3]])
        self.assertEqual(f["GEO_RECHAZO_NIVEL"]["relative_volatility"],1)
        for b in rows[18:23]: b["high"]=104
        r,f=contrasts(rows,"RANGO")
        self.assertEqual(r[NAMES[3]],"call")
        self.assertIsNone(r[NAMES[2]])
        self.assertEqual(contrasts(mirror(rows),"RANGO")[0][NAMES[3]],"put")

    def test_no_candidate_in_bad_regime_or_gap(self):
        for h,r in ((compression(),"CAOTICO"),(compression(),"UNKNOWN"),
                    (compression()[:-1],"RANGO"),(compression()[:4]+compression()[5:],"MIXTO")):
            self.assertEqual(contrasts(h,r),(dict.fromkeys(NAMES),{}))

    def test_target_changes_label_but_not_features(self):
        rows=data()
        a=screen(rows,"EURUSD-OTC",volatility=True)
        self.assertEqual(len(a["families"]),17)
        rows[-1]["close"]=101.9
        b=screen(rows,"EURUSD-OTC",volatility=True)
        self.assertEqual(len(a["context_features"]),1)
        self.assertNotEqual(a["context_features"][0]["label"],b["context_features"][0]["label"])
        self.assertEqual([{k:v for k,v in f.items() if k!="label"} for f in a["context_features"]],
                         [{k:v for k,v in f.items() if k!="label"} for f in b["context_features"]])

    def test_opt_in_preserves_original_families(self):
        a=screen(data(),"EURUSD-OTC",families=True)
        b=screen(data(),"EURUSD-OTC",volatility=True)
        self.assertEqual(a["coverage"],b["coverage"])
        self.assertEqual(a["families"],{k:v for k,v in b["families"].items() if k not in NAMES})
