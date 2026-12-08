import unittest
from evaluar_confirmaciones_secuenciales import first_confirmation, evaluate


def fixture():
    prices=[(10,11,9,10)]*3+[(10,11,8,11),(11,14,10.9,14),(14,15,13.9,15),(15,15,15,15)]
    ts=600
    candles={("A",ts+60*i):p for i,p in zip(range(-3,4),prices)}
    velas=[dict(zip(("open","max","min","close"),p)) for p in prices]
    row={"fecha_senal":str(ts),"activo":"A","direccion":"call",
         "resultado_hipotetico":"WIN","calidad_mercado":"NORMAL",
         "protocolo_sugerido":"PROTOCOLO_SWEEP","subtipo_setup":"SWEEP_RUPTURA_CONFIRMABLE"}
    return velas,row,candles


class SequentialConfirmationTest(unittest.TestCase):
    def test_models(self):
        v,_,_=fixture()
        self.assertIsNone(first_confirmation(v,"call","R0",2))
        for model in ("R1","R2","R3"):
            self.assertEqual(first_confirmation(v,"call",model,2),4)

    def test_put_symmetry(self):
        v,_,_=fixture()
        reflected=[{"open":30-x["open"],"close":30-x["close"],
                    "max":30-x["min"],"min":30-x["max"]} for x in v]
        for model in ("R1","R2","R3"):
            self.assertEqual(first_confirmation(reflected,"put",model,2),4)

    def test_future_independence(self):
        v,_,_=fixture()
        self.assertEqual(first_confirmation(v[:5],"call","R1",2),4)
        v[5]={"open":14,"close":1,"min":1,"max":14}
        self.assertEqual(first_confirmation(v,"call","R1",2),4)

    def test_wait_boundary(self):
        v,_,_=fixture()
        v[4]={"open":11,"close":11,"min":11,"max":11}
        self.assertIsNone(first_confirmation(v,"call","R1",2))
        self.assertEqual(first_confirmation(v,"call","R1",3),5)

    def test_paired_outcomes(self):
        _,r,c=fixture()
        out=evaluate([r],c)
        self.assertEqual(out["E0"]["wins"],1)
        self.assertEqual(out["models"]["R1_WAIT_2"]["E2"]["wins"],1)
        self.assertEqual(out["models"]["R0_WAIT_2"]["E2"]["n"],0)
        c["A",720]=(14,14,13,13)
        out=evaluate([r],c)
        self.assertEqual(out["models"]["R1_WAIT_2"]["win_to_loss"],1)

    def test_missing_window(self):
        _,r,c=fixture()
        del c["A",780]
        out=evaluate([r],c)
        self.assertEqual(out["missing_window"],1)
        self.assertEqual(out["E0"]["n"],0)

    def test_cohort_exclusions(self):
        _,r,c=fixture()
        for patch in ({"calidad_mercado":"SUCIO"},{"calidad_mercado":"CAOTICO"},
                      {"protocolo_sugerido":"PROTOCOLO_RUPTURA_RESISTENCIA"},
                      {"subtipo_setup":"SWEEP_SIMPLE"}):
            self.assertEqual(evaluate([{**r,**patch}],c)["cohort"],0)

    def test_label_mismatch(self):
        _,r,c=fixture()
        with self.assertRaisesRegex(ValueError,"IMMEDIATE_LABEL_MISMATCH"):
            evaluate([{**r,"resultado_hipotetico":"LOSS"}],c)

    def test_invalid_rule(self):
        v,_,_=fixture()
        with self.assertRaisesRegex(ValueError,"INVALID_RULE"):
            first_confirmation(v,"call","R1",4)


if __name__=="__main__":
    unittest.main()
