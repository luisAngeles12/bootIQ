import unittest
from comparar_incremento_r2 import compare_window, summarize, evaluate


def fixture():
    prices=[(10,11,9,10)]*3+[(10,11,8,11),(11,14,10.9,14),(14,15,13.9,15),(15,15,15,15)]
    t=600
    candles={("A",t+60*i):p for i,p in zip(range(-3,4),prices)}
    velas=[dict(zip(("open","max","min","close"),p)) for p in prices]
    row={"fecha_senal":str(t),"activo":"A","direccion":"call",
         "resultado_hipotetico":"WIN","calidad_mercado":"NORMAL",
         "protocolo_sugerido":"PROTOCOLO_SWEEP","subtipo_setup":"SWEEP_RUPTURA_CONFIRMABLE",
         "estado_tendencia":"ALCISTA","nivel_confirmacion_ia":"ALTO"}
    return velas,row,candles


class IncrementalTest(unittest.TestCase):
    def test_same_confirmation(self):
        v,r,_=fixture()
        self.assertEqual(compare_window(v,r,"observed"),(4,4,"COMPARABLE"))

    def test_missing_ia_distinguished(self):
        v,r,_=fixture()
        r.update(protocolo_sugerido="PROTOCOLO_PULLBACK",subtipo_setup="PULLBACK_GENERICO",nivel_confirmacion_ia="")
        self.assertEqual(compare_window(v,r,"observed"),(None,None,"MISSING_IA"))
        self.assertEqual(compare_window(v,r,"missing_low"),(None,4,"COMPARABLE"))
        self.assertEqual(compare_window(v,r,"missing_high"),(4,4,"COMPARABLE"))

    def test_structural_cancellation(self):
        v,r,_=fixture()
        r.update(protocolo_sugerido="PROTOCOLO_PULLBACK",subtipo_setup="PULLBACK_GENERICO",estado_tendencia="AGOTADA")
        self.assertEqual(compare_window(v,r,"observed"),(None,None,"STRUCTURAL_CANCEL"))

    def test_quality_exclusion(self):
        v,r,_=fixture()
        for q in ("SUCIO","CAOTICO","CAÓTICO"):
            self.assertEqual(compare_window(v,{**r,"calidad_mercado":q},"observed"),(None,None,"QUALITY_EXCLUDED"))

    def test_union_first(self):
        v,_,_=fixture()
        out=summarize([(4,3,"call",v,"day"),(None,4,"call",v,"day"),
                       (4,None,"call",v,"day"),(None,None,"call",v,"day")],.83)
        self.assertEqual(out["groups"],{"both":1,"original_only":1,"r2_only":1,"neither":1})
        self.assertEqual(out["timing"],{"r2_earlier":1})
        self.assertEqual(out["metrics"]["union_first"]["wins"],3)
        self.assertAlmostEqual(out["union_incremental_pnl"],.83)

    def test_paired_outcome_uses_confirmation_close(self):
        v,_,_=fixture()
        v[5]["close"]=12
        out=summarize([(3,4,"call",v,"day")],.83)
        self.assertEqual(out["paired"],{"WIN_to_LOSS":1})
        self.assertEqual(out["metrics"]["union_first"]["wins"],1)

    def test_evaluate(self):
        _,r,c=fixture()
        out=evaluate([r],c)
        self.assertEqual(out["cohort"],1)
        self.assertEqual(out["scenarios"]["observed"]["groups"]["both"],1)
        self.assertEqual(out["scenarios"]["observed"]["union_incremental_pnl"],0)

    def test_missing_window(self):
        _,r,c=fixture()
        del c["A",780]
        self.assertEqual(evaluate([r],c)["missing_window"],1)

    def test_label_mismatch(self):
        _,r,c=fixture()
        with self.assertRaisesRegex(ValueError,"IMMEDIATE_LABEL_MISMATCH"):
            evaluate([{**r,"resultado_hipotetico":"LOSS"}],c)


if __name__=="__main__":
    unittest.main()
