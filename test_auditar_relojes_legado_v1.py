import json
import unittest
from auditar_relojes_legado_v1 import profile_csv,profile_json,shadow,clock_stats
from inventariar_fuentes_reversion_v1 import NS
T=1796800000

class ClockTest(unittest.TestCase):
    def test_naive_is_conditional_not_exact(self):
        r=profile_csv(b"fecha,secret\n2026-12-20 12:00:00,not-exported\n")
        self.assertEqual(r["counts"]["naive_civil_cells"],1)
        self.assertIsNone(r["max_explicit_timestamp_ns"])
        self.assertIsNotNone(r["conditional_naive_upper_ns"])
        self.assertNotIn("not-exported",json.dumps(r))

    def test_explicit_and_naive_separate(self):
        r=profile_json(b'{"start_utc":"2026-12-20T12:00:00Z","fecha":"2026-12-20 12:00:00","monotonic_ns":999}')
        self.assertEqual(r["counts"],{"explicit_timestamp_cells":1,"naive_civil_cells":1})
        self.assertEqual(r["conditional_naive_upper_ns"]-r["max_explicit_timestamp_ns"],86400*NS)

    def test_shadow_schema(self):
        data=dict(evento="INICIO",run_id=str(T*NS),intento=1,vela_ronda=T//60,candidato_id="")
        r=shadow((json.dumps(data)+"\n").encode())
        self.assertEqual(r["rows_consistent_with_60_second_bucket"],1)
        self.assertEqual(r["max_run_id_timestamp_ns"],T*NS)
        self.assertEqual(r["conditional_m1_bucket_end_ns"],(T//60+1)*60*NS)

    def test_shadow_mismatched_bucket(self):
        data=dict(evento="INICIO",run_id=str(T*NS),intento=1,vela_ronda=T//60-100,candidato_id="")
        r=shadow(json.dumps(data).encode())
        self.assertEqual(r["unresolved_rows"],1)
        self.assertIsNone(r["conditional_m1_bucket_end_ns"])

    def test_unknown_fields_not_interpreted(self):
        r=profile_json(b'{"monotonic_ns":1796800000000000000,"delay":1796800000}')
        self.assertEqual(r["counts"],{})
        self.assertIsNone(r["max_explicit_timestamp_ns"])

if __name__=="__main__":unittest.main()
