import csv
import tempfile
import unittest
from pathlib import Path
from preparar_particiones_velas_practice import preparar, huella


class ParticionesVelasTest(unittest.TestCase):
    def crear(self, p, activo, offset=0, salto=None):
        with p.open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=["activo","tipo","from","open","close","max","min","volume"])
            w.writeheader()
            for i in range(2000):
                if i == salto:
                    continue
                w.writerow({"activo":activo,"tipo":"turbo","from":1760000040+(i+offset)*60,
                    "open":1,"close":2,"max":3,"min":0,"volume":1})

    def test_cortes_comunes_y_original_intacto(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"src"; src.mkdir()
            a=src/"a.csv"; b=src/"b.csv"
            self.crear(a,"A-OTC",salto=500); self.crear(b,"B-OTC",offset=10)
            sha=huella(a)
            out=Path(d)/"out"
            r=preparar(src,out)
            self.assertEqual(huella(a),sha)
            self.assertEqual(len(r["registros"]),6)
            for parte in ("train","validacion","oos"):
                self.assertEqual(len(list((out/parte).glob("*.csv"))),2)
            self.assertLess(max(x["fin"] for x in r["registros"] if x["parte"]=="train"),
                            min(x["inicio"] for x in r["registros"] if x["parte"]=="validacion"))
            self.assertLess(max(x["fin"] for x in r["registros"] if x["parte"]=="validacion"),
                            min(x["inicio"] for x in r["registros"] if x["parte"]=="oos"))
            self.assertFalse(r["autoriza_memoria_productiva"])
            with self.assertRaises(FileExistsError):
                preparar(src,out)

    def test_rechaza_activo_repetido(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"src"; src.mkdir()
            self.crear(src/"a.csv","A-OTC"); self.crear(src/"b.csv","A-OTC")
            with self.assertRaisesRegex(ValueError,"ACTIVO_AUSENTE_O_REPETIDO"):
                preparar(src,Path(d)/"out")
