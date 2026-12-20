import unittest
from unittest.mock import patch
from auditar_minutos_intravela_v3 import reconstruir
from reconciliar_resultados_intravela_v2 import PrefixContext,replay_context
from tests.test_reconciliar_resultados_intravela_v2 import replay_fixture, NS

class PrefixParityTests(unittest.TestCase):
    def test_shortcut_and_strict_cutoffs(self):
        rows=replay_fixture()
        bars=reconstruir(rows)["SYNTHETIC"]
        history=bars[:24]
        entry=next(r for r in rows if r["payload"]["candles"]["1"]["from"]==1500)
        seq=entry["sequence"]
        index=PrefixContext(rows)
        for cutoff in (entry["processing_perf"]["received_ns"],
                       entry["processing_perf"]["normalized_ns"],
                       (1500-1)*NS,1500*NS+2):
            self.assertEqual(index.context(history,seq,cutoff),
                             replay_context(rows,history,seq,cutoff))
        with patch("reconciliar_resultados_intravela_v2.replay_context",
                   side_effect=AssertionError("unexpected fallback")):
            self.assertEqual(index.context(history,seq,
                             entry["processing_perf"]["normalized_ns"])[0],"CONTEXT_IDENTICAL")
    def test_late_observation_forces_original_reconstruction(self):
        rows=replay_fixture()
        late=dict(rows[60])
        last=rows[-1]
        late.update(sequence=last["sequence"]+1,monotonic_ns=last["monotonic_ns"]+1,
                    processing_perf=dict(received_ns=last["processing_perf"]["received_ns"]+10,
                                         normalized_ns=last["processing_perf"]["normalized_ns"]+10))
        rows.append(late)
        bars=reconstruir(rows)["SYNTHETIC"]
        history=bars[:24]
        entry=next(r for r in rows if r["payload"]["candles"]["1"]["from"]==1500)
        seq=entry["sequence"];cutoff=entry["processing_perf"]["normalized_ns"]
        original=replay_context(rows,history,seq,cutoff)
        with patch("reconciliar_resultados_intravela_v2.replay_context",
                   wraps=replay_context) as fallback:
            self.assertEqual(PrefixContext(rows).context(history,seq,cutoff),original)
            fallback.assert_called_once()

if __name__=="__main__":
    unittest.main()
