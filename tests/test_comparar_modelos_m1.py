import unittest
from unittest.mock import patch
from comparar_modelos_m1 import compare, MODELS


def old(t, label="WIN", p=.6):
    return {"fecha_senal":t,"activo":"A","label":label,
            "prob":{m:p for m in MODELS}}


def new(t,y=1,p=.6):
    return {"t":t,"asset":"A","p":p,"base":.5,"y":y,
            "train_n":100,"cutoff":86400}


class MatchedTest(unittest.TestCase):
    @patch("comparar_modelos_m1.historical")
    @patch("comparar_modelos_m1.logistic")
    def test_matched_only(self, logistic, historical):
        logistic.return_value=([new(86400),new(86460,0)],3)
        historical.return_value=[old(60),old(86400),old(86460,"LOSS")]
        report=compare([{}, {}, {}],{})
        self.assertEqual(report["matched_n"],2)
        self.assertEqual(report["baseline"]["wins"],1)
        for m in MODELS+("M5","base"):
            self.assertEqual(report["models"][m]["n"],2)
            self.assertEqual(report["models"][m]["by_asset"]["A"]["n"],2)
        self.assertAlmostEqual(report["models"]["M5"]["ece"],.1)
        self.assertAlmostEqual(report["models"]["M5"]["fixed_cutoffs"]["0.6"]["pnl_units"],-.17)

    @patch("comparar_modelos_m1.historical")
    @patch("comparar_modelos_m1.logistic")
    def test_label_mismatch(self,logistic,historical):
        logistic.return_value=([new(86400)],1)
        historical.return_value=[old(86400,"LOSS")]
        with self.assertRaisesRegex(ValueError,"LABEL_MISMATCH"):
            compare([{}],{})

    @patch("comparar_modelos_m1.historical")
    @patch("comparar_modelos_m1.logistic")
    def test_missing_match(self,logistic,historical):
        logistic.return_value=([new(86400)],1)
        historical.return_value=[]
        with self.assertRaises(KeyError):
            compare([{}],{})

    @patch("comparar_modelos_m1.historical")
    @patch("comparar_modelos_m1.logistic")
    def test_blocks(self,logistic,historical):
        logistic.return_value=([new(86400+i*60) for i in range(21)],21)
        historical.return_value=[old(86400+i*60) for i in range(21)]
        r=compare([{}]*21,{})["models"]["M5"]["fixed_cutoffs"]["0.6"]
        self.assertEqual(r["blocks_pass"],1)
        self.assertEqual(r["remainder"]["n"],1)
        self.assertEqual(r["coverage"],1)

    def test_empty(self):
        r=compare([],{})
        self.assertEqual(r["matched_n"],0)
        self.assertIsNone(r["models"]["M5"]["ece"])

    def test_invalid_payout(self):
        for p in (0,-1,2,float("nan")):
            with self.subTest(p=p),self.assertRaises(ValueError):
                compare([],{},p)


if __name__=="__main__":
    unittest.main()
