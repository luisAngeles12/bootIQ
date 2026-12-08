import json
import unittest
from auditar_competencia_m1 import audit


def candidate(direction="CALL", selected=True, score=2):
    return {"patron":"P","direccion":direction,"seleccionada":selected,
            "clave_ranking_v3":[0,0,0,score,0,0]}


def row(candidates, label="LOSS", quality="NORMAL"):
    return {"fecha_senal":"120","activo":"A","patron":"P","direccion":"CALL",
            "resultado_hipotetico":label,"calidad_mercado":quality,
            "cantidad_candidatas_evaluadas":str(len(candidates)),
            "resumen_competencia_estrategias":json.dumps(candidates)}


def candles(close=9):
    return {("A",60):(10,11,9,10),("A",120):(10,11,8,close)}


class CompetitionTest(unittest.TestCase):
    def test_opposite(self):
        r=audit([row([candidate(),candidate("PUT",False,1)])],candles())
        self.assertEqual(r["opposite_direction_groups"],1)
        self.assertEqual(r["oracle_extra_wins"],1)
        self.assertEqual(r["selected_wins"],0)

    def test_same_direction(self):
        r=audit([row([candidate(),candidate("CALL",False,1)])],candles())
        self.assertEqual(r["same_direction_competitive_groups"],1)
        self.assertEqual(r["oracle_extra_wins"],0)

    def test_flat(self):
        r=audit([row([candidate(),candidate("PUT",False,1)])],candles(10))
        self.assertEqual(r["opposite_flat_groups"],1)
        self.assertEqual(r["oracle_wins"],0)

    def test_rank_mismatch(self):
        with self.assertRaisesRegex(ValueError,"RANK_MISMATCH"):
            audit([row([candidate(),candidate("PUT",False,3)])],candles())

    def test_tie_stable(self):
        r=audit([row([candidate(),candidate("PUT",False,2)])],candles())
        self.assertEqual(r["verified_groups"],1)

    def test_selection_count(self):
        with self.assertRaisesRegex(ValueError,"INVALID_SELECTION_COUNT"):
            audit([row([candidate(),candidate()])],candles())

    def test_label_mismatch(self):
        with self.assertRaisesRegex(ValueError,"LABEL_MISMATCH"):
            audit([row([candidate()],"WIN")],candles())

    def test_missing_candle(self):
        with self.assertRaisesRegex(ValueError,"MISSING_LABEL_CANDLES"):
            audit([row([candidate()])],{})

    def test_excluded_quality(self):
        r=audit([row([candidate()],quality="SUCIO")],candles())
        self.assertEqual(r["excluded_quality"],1)
        self.assertEqual(r["eligible_groups"],0)

    def test_incomplete(self):
        r=row([candidate()])
        r["cantidad_candidatas_evaluadas"]="2"
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_COMPETITION"):
            audit([r],candles())


if __name__=="__main__":
    unittest.main()
