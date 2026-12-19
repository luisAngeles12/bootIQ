import unittest
from unittest.mock import patch
from reconciliar_resultados_intravela_v2 import replay_diagnostics, later_reference, causal_replay, signal_quality

from reconciliar_resultados_intravela_v2 import resumen, _candle_close


class ReconcileIntravelaTests(unittest.TestCase):
    def test_summary(self):
        counter = {"WIN": 3, "LOSS": 2, "FLAT": 1}
        r = resumen(counter)
        self.assertEqual(r["WIN"], 3)
        self.assertEqual(r["WR"], 60.0)
        self.assertEqual(r["PNL83"], 0.49)
        self.assertEqual(r["PNL75"], 0.25)

    def test_candle_close_is_last_observed_value(self):
        rows = [
            {
                "quality": {"event_ns_candidate": 10},
                "payload": {
                    "value": 1.0,
                    "candles": {"1": {"from": 100, "to": 101, "open": 0.99,
                                      "max": 1.01, "min": 0.98}},
                },
            },
            {
                "quality": {"event_ns_candidate": 20},
                "payload": {
                    "value": 1.02,
                    "candles": {"1": {"from": 100, "to": 101, "open": 0.99,
                                      "max": 1.03, "min": 0.98}},
                },
            },
        ]
        c = _candle_close(rows)
        self.assertEqual(c["open"], 0.99)
        self.assertEqual(c["close"], 1.02)
        self.assertEqual(c["high"], 1.03)
        self.assertEqual(c["low"], 0.98)


NS = 10**9

def replay_fixture():
    rows = []
    for seq,t in enumerate(range(59,1560),1):
        tick = (t+1)*NS
        rows.append(dict(session="synthetic",channel="candles-generated",asset="SYNTHETIC",
            sequence=seq,monotonic_ns=tick,receive_ns=tick,
            processing_perf=dict(received_ns=tick,dequeued_ns=tick+1,normalized_ns=tick+2),
            quality=dict(event_ns_candidate=tick,timestamp_unit_candidate="ns",out_of_order=False,duplicate_in_cache=False),
            payload=dict(value=11.0,candles={"1":dict({"from":t},to=t+1,open=10,max=12,min=9)})))
    return rows


class CausalReplayTests(unittest.TestCase):
    def forced_replay(self, rows, regime="RANGO"):
        signal = dict(operable=False,direccion="call",razon="TEST")
        none = dict(operable=False,direccion=None,razon="TEST")
        module = "reconciliar_resultados_intravela_v2."
        with patch(module+"diagnosticar_contexto",return_value={"estado":regime}), \
             patch(module+"rechazo_zona",return_value=signal), \
             patch(module+"rechazo_mecha",return_value=none), \
             patch(module+"rechazo_mecha_v2",return_value=none):
            return replay_diagnostics(rows)

    def test_replay_context_and_deterministic_reference(self):
        rows = replay_fixture()
        r = self.forced_replay(rows)
        self.assertEqual(r["coverage"]["receipt_CONTEXT_IDENTICAL"],1)
        self.assertEqual(r["coverage"]["normalized_CONTEXT_IDENTICAL"],1)
        self.assertEqual(r["detector_diagnostics"]["BASE"]["call"],1)
        signal = r["signals"][0]
        self.assertEqual(signal["minute"],1500)
        self.assertEqual(signal["references"]["0"]["status"],"OBSERVED_REFERENCE_ONLY")
        self.assertEqual(signal["references"]["0"],self.forced_replay(rows)["signals"][0]["references"]["0"])
        self.assertNotIn("WIN",str(r))
        self.assertEqual(r["signal_quality"]["candidates"],1)
        self.assertEqual(signal["receipt_quality_windows"]["120"],"NO_DIAGNOSTIC_FLAG")
        self.assertEqual(r["signal_quality"]["by_detector"]["BASE"]["120"],{"NO_DIAGNOSTIC_FLAG":1})

    def test_late_history_at_receipt_only(self):
        rows = replay_fixture()
        entry = rows[1500-59]
        previous = rows[1499-59]
        tick = entry["processing_perf"]["received_ns"]
        previous["processing_perf"]["normalized_ns"] = tick
        r = self.forced_replay(rows)
        self.assertEqual(r["coverage"]["receipt_CONTEXT_INCOMPLETE"],1)
        self.assertEqual(r["coverage"]["normalized_CONTEXT_IDENTICAL"],1)

    def test_missing_processing_fails_closed(self):
        rows = replay_fixture()
        del rows[1]["processing_perf"]
        with self.assertRaisesRegex(ValueError,"REPLAY_REQUIRES_HIGH_RESOLUTION"):
            replay_diagnostics(rows)

    def test_regime_blocks_signals(self):
        for regime in ("SUCIO","CAOTICO"):
            r = self.forced_replay(replay_fixture(),regime)
            self.assertEqual(r["coverage"]["blocked_regime"],1)
            self.assertEqual(r["signals"],[])

    def test_quality_is_receipt_time_and_does_not_filter_candidates(self):
        rows = replay_fixture()
        entry = rows[1500-59]
        rows[1501-59]["quality"]["out_of_order"] = True
        candidates = [
            dict(asset="SYNTHETIC",detector=name,entry_sequence=entry["sequence"])
            for name in ("BASE","MECHA_V1")
        ]
        r = signal_quality(rows,candidates)
        self.assertEqual(r["candidates"],2)
        self.assertEqual(r["unique_entry_sequences"],1)
        self.assertEqual(r["windows"]["120"],{"NO_DIAGNOSTIC_FLAG":2})
        entry["quality"]["out_of_order"] = True
        r = signal_quality(rows,candidates)
        self.assertEqual(r["windows"]["5"],{"FLAGGED_CONTEXT":2})
        self.assertEqual(len(candidates),2)

    def test_quality_missing_or_wrong_sequence_fails(self):
        rows = replay_fixture()
        with self.assertRaisesRegex(ValueError,"SIGNAL_QUALITY_SEQUENCE_MISSING"):
            signal_quality(rows,[dict(asset="SYNTHETIC",detector="BASE",entry_sequence=99999)])
        with self.assertRaisesRegex(ValueError,"SIGNAL_QUALITY_STREAM_MISMATCH"):
            signal_quality(rows,[dict(asset="OTHER",detector="BASE",entry_sequence=1)])

    def test_invalid_first_reference_not_skipped(self):
        rows = replay_fixture()
        entry = rows[1500-59]
        subsequent = rows[1501-59:]
        subsequent[0]["quality"]["out_of_order"] = True
        times = [r["processing_perf"]["received_ns"] for r in subsequent]
        r = later_reference(subsequent,times,entry,1500,entry["processing_perf"]["normalized_ns"])
        self.assertEqual(r,{"status":"QUOTE_UNVERIFIED"})

    def test_strict_deadline(self):
        rows = replay_fixture()
        entry = rows[1500-59]
        subsequent = rows[1501-59:]
        times = [r["processing_perf"]["received_ns"] for r in subsequent]
        r = later_reference(subsequent,times,entry,1500,times[0])
        self.assertEqual(r["sequence"],subsequent[1]["sequence"])

    def test_incomplete_manifest_fails_closed(self):
        with patch("reconciliar_resultados_intravela_v2.verify",return_value={
            "capture_state":"INCOMPLETE","authorizes_trades":False,
            "authorizes_learning":False,"evaluation_sealed":True
        }):
            with self.assertRaisesRegex(ValueError,"UNSAFE_CAPTURE"):
                causal_replay("unused")


if __name__ == "__main__":
    unittest.main()

