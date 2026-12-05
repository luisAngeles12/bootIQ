"""Regresion: OOS no comparte eventos ni fechas con TRAIN/VALIDACION."""
import unittest
from verificar_particion_train_valid_practice import (verificar_tres_particiones, verificar_particion)


def evento(ts, activo="USDINR-OTC", direccion="CALL"):
    return {"fecha": str(ts), "activo": activo, "direccion": direccion}


class TresParticionesTests(unittest.TestCase):
    def setUp(self):
        self.train = [evento(1700000000 + i * 60) for i in range(20)]
        self.validacion = [evento(1700100000 + i * 60) for i in range(20)]
        self.oos = [evento(1700200000 + i * 60) for i in range(20)]

    def test_tres_cohortes_independientes_aceptadas_sin_autorizar(self):
        r = verificar_tres_particiones(self.train, self.validacion, self.oos)
        self.assertTrue(r["apta_para_experimento_cronologico"])
        self.assertEqual((r["train_validos"], r["validacion_validos"], r["oos_validos"]), (20, 20, 20))
        self.assertTrue(r["oos_reservado_sin_entrenamiento"])
        self.assertFalse(r["entrenamiento_ejecutado"])
        self.assertFalse(r["operaciones_autorizadas"])

    def test_solapamiento_train_oos_rechazado(self):
        oos = [self.train[0]] + self.oos
        r = verificar_tres_particiones(self.train, self.validacion, oos)
        self.assertFalse(r["apta_para_experimento_cronologico"])
        self.assertEqual(r["descartes"]["oos"]["EVENTO_COMPARTIDO_TRAIN_VALID"], 1)

    def test_solapamiento_validacion_oos_rechazado(self):
        oos = [self.validacion[2]] + self.oos
        r = verificar_tres_particiones(self.train, self.validacion, oos)
        self.assertFalse(r["apta_para_experimento_cronologico"])
        self.assertEqual(r["descartes"]["oos"]["EVENTO_COMPARTIDO_TRAIN_VALID"], 1)

    def test_misma_vela_m1_con_distintos_segundos_y_direcciones_se_rechaza(self):
        train = list(self.train)
        validacion = list(self.validacion)
        train[-1] = evento(1700100010, direccion="CALL")
        validacion[0] = evento(1700100020, direccion="PUT")
        r = verificar_tres_particiones(train, validacion, self.oos)
        self.assertTrue(r["separacion_cronologica_estricta"])
        self.assertEqual(r["velas_m1_compartidas"], 1)
        self.assertFalse(r["apta_para_experimento_cronologico"])
        dos = verificar_particion(train, validacion)
        self.assertEqual(dos["velas_m1_compartidas"], 1)
        self.assertFalse(dos["apta_para_experimento_cronologico"])

    def test_misma_vela_en_otro_activo_no_es_solapamiento(self):
        train = list(self.train)
        validacion = list(self.validacion)
        train[-1] = evento(1700100010, activo="EURUSD")
        validacion[0] = evento(1700100020, activo="USDINR-OTC")
        r = verificar_tres_particiones(train, validacion, self.oos)
        self.assertTrue(r["apta_para_experimento_cronologico"])
        self.assertEqual(r["velas_m1_compartidas"], 0)

    def test_desorden_cronologico_rechazado(self):
        r = verificar_tres_particiones(self.validacion, self.train, self.oos)
        self.assertFalse(r["separacion_cronologica_estricta"])
        self.assertFalse(r["apta_para_experimento_cronologico"])

    def test_oos_sin_zona_horaria_rechazado(self):
        oos = [{"fecha": "2026-11-29 12:30:00", "activo": "USDINR-OTC", "direccion": "CALL"}]
        r = verificar_tres_particiones(self.train, self.validacion, oos)
        self.assertFalse(r["apta_para_experimento_cronologico"])
        self.assertEqual(r["descartes"]["oos"]["FECHA_SIN_ZONA_HORARIA"], 1)

    def test_oos_duplicado_local_rechazado(self):
        r = verificar_tres_particiones(self.train, self.validacion, self.oos + self.oos[:1])
        self.assertFalse(r["apta_para_experimento_cronologico"])
        self.assertEqual(r["descartes"]["oos"]["EVENTO_DUPLICADO_LOCAL"], 1)


if __name__ == "__main__":
    unittest.main()
