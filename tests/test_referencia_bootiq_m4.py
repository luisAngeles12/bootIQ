import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import referencia_bootiq_m4 as m


class AdapterTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.source=self.root/"source"
        self.source.mkdir()
        self.output=self.root/"output"
        self.raw=b"test fixture"
        (self.source/"a.csv").write_bytes(self.raw)
        (self.source/"manifest.json").write_text(json.dumps({"files":[{"asset":"A","file":"a.csv"}]}))
        for p in (patch.object(m,"load_development",return_value=[1]),
                  patch.object(m,"HASHES_INICIALES",{"A":hashlib.sha256(self.raw).hexdigest()})):
            p.start()
            self.addCleanup(p.stop)

    def child(self,args,*,cwd,env,check):
        self.assertNotEqual(cwd,self.source)
        self.assertEqual(Path(env["BOOTIQ_DATASET_DIR"],"a.csv").read_bytes(),self.raw)
        self.assertEqual(env["BOOTIQ_BACKTEST_ESTADISTICAS_AISLADAS"],"1")
        self.assertEqual(env["BOOTIQ_EXPERIMENTO_BOOTSTRAP_PRACTICE"],"0")
        self.assertEqual(env["BOOTIQ_SOLO_OBSERVACION"],"1")
        self.assertFalse(Path(env["BOOTIQ_RUTA_APRENDIZAJE"]).exists())
        self.assertTrue(check)
        (cwd/m.RESULT).write_bytes(b"result")

    def test_success(self):
        with patch.object(m.subprocess,"run",side_effect=self.child):
            r=m.run(self.source,self.output)
        self.assertEqual(r["sha256"],hashlib.sha256(b"result").hexdigest())
        self.assertEqual(json.loads((self.output/"manifest.json").read_text()),r)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertFalse(r["full_top20"])
        self.assertFalse(r["live_parity"])
        self.assertEqual((self.source/"a.csv").read_bytes(),self.raw)

    def test_existing_output(self):
        self.output.mkdir()
        with self.assertRaisesRegex(ValueError,"INVALID_OUTPUT"):
            m.run(self.source,self.output)

    def test_nested_output(self):
        with self.assertRaisesRegex(ValueError,"INVALID_OUTPUT"):
            m.run(self.source,self.source/"output")

    def test_changed_source(self):
        (self.source/"a.csv").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"SOURCE_CHANGED"):
            m.run(self.source,self.output)

    def test_child_failure(self):
        with patch.object(m.subprocess,"run",side_effect=subprocess.CalledProcessError(1,"child")):
            with self.assertRaises(subprocess.CalledProcessError):
                m.run(self.source,self.output)
        self.assertFalse(self.output.exists())

    def test_missing_result(self):
        with patch.object(m.subprocess,"run"):
            with self.assertRaisesRegex(RuntimeError,"MISSING_BACKTEST_RESULT"):
                m.run(self.source,self.output)
        self.assertFalse(self.output.exists())

    def test_unexpected_memory_write(self):
        def child(args,*,cwd,env,check):
            self.child(args,cwd=cwd,env=env,check=check)
            Path(env["BOOTIQ_RUTA_APRENDIZAJE"]).touch()
        with patch.object(m.subprocess,"run",side_effect=child):
            with self.assertRaisesRegex(RuntimeError,"UNEXPECTED_MEMORY_WRITE"):
                m.run(self.source,self.output)
        self.assertFalse(self.output.exists())


class ChildGuardTests(unittest.TestCase):
    def check_child(self,mode="PRACTICE",candle=60,learning=False):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"config.py").write_text(f"MODO_CUENTA={mode!r}\nCANDLE_TIME={candle}\n")
            (root/"backtest_bot_real.py").write_text(
                f"ACTUALIZAR_APRENDIZAJE={learning!r}\n"
                "ACTUALIZAR_APRENDIZAJE_PROTOCOLO=False\n"
                "MODO_EXPERIMENTO=MODO_EXPERIMENTO_OUT_OF_SAMPLE='OOS'\n"
                "MODO_BACKTEST=MODO_BACKTEST_FILTRADO='FILTER'\n"
                "MAX_ACTIVOS_ANALIZAR=20\nPASO_RONDA=1\n"
                "def main():\n    print('MOCK_BACKTEST_EXECUTED')\n")
            return subprocess.run([sys.executable,"-c",m.CHILD,tmp],cwd=root,
                                  capture_output=True,text=True)

    def test_practice_allowed(self):
        r=self.check_child()
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertIn("MOCK_BACKTEST_EXECUTED",r.stdout)

    def test_real_rejected(self):
        r=self.check_child(mode="REAL")
        self.assertNotEqual(r.returncode,0)
        self.assertIn("PRACTICE_M1_REQUIRED",r.stderr)
        self.assertNotIn("MOCK_BACKTEST_EXECUTED",r.stdout)

    def test_non_m1_rejected(self):
        r=self.check_child(candle=300)
        self.assertNotEqual(r.returncode,0)
        self.assertIn("PRACTICE_M1_REQUIRED",r.stderr)

    def test_learning_rejected(self):
        r=self.check_child(learning=True)
        self.assertNotEqual(r.returncode,0)
        self.assertIn("UNEXPECTED_BACKTEST_CONFIGURATION",r.stderr)
        self.assertNotIn("MOCK_BACKTEST_EXECUTED",r.stdout)
