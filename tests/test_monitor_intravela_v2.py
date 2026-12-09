import unittest
from unittest.mock import patch
from monitor_intravela_v2 import Monitor
from telemetria_intravela_v2 import Timing

class Tests(unittest.TestCase):
    def test_invalid_interval(self):
        for value in (0,-1,2,True,"0.1",float("nan")):
            with self.assertRaises(ValueError):
                Monitor(Timing(),value)

    def test_default(self):
        m=Monitor(Timing())
        self.assertEqual(m.period_ns,100000000)

    def test_lifecycle(self):
        m=Monitor(Timing())
        m.start()
        r=m.finish()
        self.assertFalse(m.thread.is_alive())
        self.assertIsNone(r["error"])
        self.assertGreaterEqual(r["elapsed_seconds"],0)
        self.assertGreaterEqual(r["cpu_seconds"],0)

    def test_deterministic_scheduler_sample(self):
        t=Timing()
        m=Monitor(t,.1)
        with patch.object(m.stop,"wait",side_effect=[False,False,True]), \
             patch("monitor_intravela_v2.time.perf_counter_ns",
                   side_effect=[0,100000000,350000000,400000000]), \
             patch("monitor_intravela_v2.time.process_time_ns",
                   side_effect=[0,100000000]):
            m._run()
        self.assertEqual(m.samples,2)
        self.assertEqual(m.elapsed_ns,400000000)
        self.assertEqual(m.cpu_ns,100000000)
        self.assertEqual(t.report()["monitor_interval"]["max_ms"],250)
        self.assertEqual(t.report()["monitor_schedule_late"]["max_ms"],150)

    def test_monitor_error(self):
        m=Monitor(Timing())
        with patch("monitor_intravela_v2.time.perf_counter_ns",
                   side_effect=RuntimeError("clock")):
            m._run()
        self.assertEqual(m.error,"RuntimeError")
        self.assertTrue(m.ready.is_set())

    def test_no_broker_dependency(self):
        m=Monitor(Timing(),.02)
        m.start()
        result=m.finish()
        self.assertEqual(result["interval_seconds"],.02)
        self.assertIn("limitations",result)
