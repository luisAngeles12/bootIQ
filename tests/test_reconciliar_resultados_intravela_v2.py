import unittest
from unittest.mock import patch
from reconciliar_resultados_intravela_v2 import replay_diagnostics, later_reference, causal_replay, signal_quality, development_label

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
    def forced_replay(self, rows, regime="RANGO", development_study=False):
        signal = dict(operable=False,direccion="call",razon="TEST")
        none = dict(operable=False,direccion=None,razon="TEST")
        module = "reconciliar_resultados_intravela_v2."
        with patch(module+"diagnosticar_contexto",return_value={"estado":regime}), \
             patch(module+"rechazo_zona",return_value=signal), \
             patch(module+"rechazo_mecha",return_value=none), \
             patch(module+"rechazo_mecha_v2",return_value=none):
            return replay_diagnostics(rows, development_study=development_study)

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
        self.assertNotIn("development_study",r)
        d = r["detector_reason_diagnostics"]
        self.assertEqual(d["by_detector"]["BASE"]["candidate"],{"TEST":1})
        self.assertEqual(d["by_detector"]["MECHA_V2"]["no_signal"],{"TEST":1})
        self.assertEqual(d["by_regime"]["RANGO"]["MECHA_V2"],{"NO_SIGNAL":1})
        self.assertEqual(r["signal_quality"]["candidates"],1)
        self.assertEqual(signal["receipt_quality_windows"]["120"],"NO_DIAGNOSTIC_FLAG")
        self.assertEqual(r["signal_quality"]["by_detector"]["BASE"]["120"],{"NO_DIAGNOSTIC_FLAG":1})

    def test_v2_attrition_counts_only_v1_candidates(self):
        module = "reconciliar_resultados_intravela_v2."
        no = dict(operable=False,direccion=None,razon="NO_BASE")
        v1 = dict(operable=False,direccion="call",razon="V1_PATTERN")
        v2 = dict(operable=False,direccion=None,razon="RECUPERACION_ESTRUCTURAL_DEBIL")
        with patch(module+"diagnosticar_contexto",return_value={"estado":"RANGO"}), \
             patch(module+"rechazo_zona",return_value=no), \
             patch(module+"rechazo_mecha",return_value=v1), \
             patch(module+"rechazo_mecha_v2",return_value=v2):
            r = replay_diagnostics(replay_fixture())
        d = r["detector_reason_diagnostics"]
        self.assertEqual(d["v2_given_v1"]["v1_candidates"],1)
        self.assertEqual(d["v2_given_v1"]["v2_no_signal"],1)
        self.assertEqual(d["v2_rejection_reasons_given_v1"],{"RECUPERACION_ESTRUCTURAL_DEBIL":1})
        self.assertEqual(len(r["signals"]),1)
        self.assertEqual(r["signals"][0]["reason"],"V1_PATTERN")

    def test_verified_compressed_development_study(self):
        import hashlib
        import json
        import tempfile
        from almacenar_intravela_v2 import SegmentWriter
        from esquema_intravela_v2 import normalize
        base=1797651060
        with tempfile.TemporaryDirectory() as tmp:
            w=SegmentWriter(tmp,"synthetic",compression_level=6,max_records=500)
            for seq,t in enumerate(range(59,1560),1):
                begin=base+t
                tick=(begin+1)*NS
                value=12.0 if t==1559 else 11.0
                msg=dict(name="candles-generated",msg=dict(active_id=1,at=tick,
                    bid=10,ask=11,value=value,candles={"1":dict({"from":begin},to=begin+1,open=10,max=12,min=9)}))
                row=normalize(json.dumps(msg),ids={"1":"SYNTHETIC"},receive_ns=tick,
                              monotonic_ns=tick,sequence=seq,session="synthetic")
                row["processing_perf"]=dict(received_ns=tick,dequeued_ns=tick+1,normalized_ns=tick+2)
                w.append(row)
            w.finish(complete=True)
            sha=hashlib.sha256((w.path/"manifest.json").read_bytes()).hexdigest()
            module="reconciliar_resultados_intravela_v2."
            yes=dict(operable=False,direccion="call",razon="TEST")
            no=dict(operable=False,direccion=None,razon="TEST")
            with patch(module+"diagnosticar_contexto",return_value={"estado":"RANGO"}), \
                 patch(module+"rechazo_zona",return_value=yes), \
                 patch(module+"rechazo_mecha",return_value=no), \
                 patch(module+"rechazo_mecha_v2",return_value=no):
                study=causal_replay(w.path,development_sha=sha)
                normal=causal_replay(w.path)
            self.assertEqual(study["status"],"DEVELOPMENT_DIRECTIONAL_STUDY_ONLY")
            self.assertFalse(study["authorizes_trades"])
            self.assertFalse(study["authorizes_learning"])
            self.assertTrue(study["evaluation_sealed"])
            self.assertEqual(study["development_study"]["detectors"]["BASE"]["0"]["DIRECTIONAL_MATCH"],1)
            self.assertEqual(study["detector_diagnostics"],normal["detector_diagnostics"])
            self.assertNotIn("development_study",normal)

    def test_extended_family_is_opt_in_and_same_context(self):
        module="reconciliar_resultados_intravela_v2."
        yes=dict(operable=False,direccion="call",razon="TEST_V3")
        no=dict(operable=False,direccion=None,razon="TEST_V4")
        with patch(module+"rechazo_mecha_v3",return_value=yes) as v3, patch(module+"rechazo_mecha_v4",return_value=no) as v4:
            default=replay_diagnostics(replay_fixture())
            v3.assert_not_called()
            v4.assert_not_called()
            expanded=replay_diagnostics(replay_fixture(),development_study=True,extended_mecha_family=True)
            v3.assert_called_once()
            v4.assert_called_once()
            self.assertEqual(v3.call_args.args[0],v4.call_args.args[0])
            self.assertEqual(len(v3.call_args.args[0]),24)
        self.assertNotIn("comparison_family",default)
        self.assertEqual(expanded["coverage"],default["coverage"])
        self.assertEqual(expanded["comparison_family"],"EXPLICIT_MECHA_V1_TO_V4_PLUS_BASE")
        for name in ("BASE","MECHA_V1","MECHA_V2"):
            self.assertEqual(expanded["detector_diagnostics"][name],default["detector_diagnostics"][name])
        self.assertEqual(expanded["detector_diagnostics"]["MECHA_V3"],{"call":1})
        self.assertEqual(expanded["detector_diagnostics"]["MECHA_V4"],{"NO_SIGNAL":1})
        self.assertEqual(expanded["development_study"]["detectors"]["MECHA_V3"]["0"]["FLAT"],1)
        self.assertEqual(expanded["detector_reason_diagnostics"]["by_detector"]["MECHA_V4"]["no_signal"],{"TEST_V4":1})
        self.assertEqual(expanded["signal_quality"]["by_detector"]["MECHA_V3"]["5"],{"NO_DIAGNOSTIC_FLAG":1})

    def test_extended_family_respects_veto_before_detector_invocation(self):
        module="reconciliar_resultados_intravela_v2."
        for regime in ("SUCIO","CAOTICO"):
            with patch(module+"diagnosticar_contexto",return_value={"estado":regime}), patch(module+"rechazo_mecha_v3") as v3, patch(module+"rechazo_mecha_v4") as v4:
                r=replay_diagnostics(replay_fixture(),extended_mecha_family=True)
                v3.assert_not_called()
                v4.assert_not_called()
            self.assertEqual(r["coverage"]["blocked_regime"],1)
            self.assertEqual(r["signals"],[])

    def test_explicit_development_directional_study(self):
        rows = replay_fixture()
        rows[-1]["payload"]["value"] = 12.0
        r = self.forced_replay(rows,development_study=True)
        for budget, counts in r["development_study"]["detectors"]["BASE"].items():
            self.assertEqual(counts["candidates"],1)
            self.assertEqual(counts["DIRECTIONAL_MATCH"],1)
            self.assertEqual(counts["UNVERIFIED"],0)
        self.assertEqual(r["development_study"]["detectors"]["MECHA_V2"]["0"]["candidates"],0)
        self.assertEqual(r["coverage"]["evaluated"],1)
        self.assertNotIn("PNL",str(r))
        rows[-1]["payload"]["value"] = 10.0
        r = self.forced_replay(rows,development_study=True)
        self.assertEqual(r["development_study"]["detectors"]["BASE"]["0"]["DIRECTIONAL_MISMATCH"],1)
        rows[-1]["payload"]["value"] = 11.0
        r = self.forced_replay(rows,development_study=True)
        self.assertEqual(r["development_study"]["detectors"]["BASE"]["0"]["FLAT"],1)

    def test_unverified_quote_does_not_count_as_directional_result(self):
        rows = replay_fixture()
        with patch("reconciliar_resultados_intravela_v2.later_reference",return_value={"status":"QUOTE_UNVERIFIED"}):
            r = self.forced_replay(rows,development_study=True)
        self.assertEqual(r["development_study"]["detectors"]["BASE"]["0"]["candidates"],1)
        self.assertEqual(r["development_study"]["detectors"]["BASE"]["0"]["UNVERIFIED"],1)
        self.assertEqual(r["development_study"]["detectors"]["BASE"]["0"]["DIRECTIONAL_MATCH"],0)

    def test_study_requires_exact_manifest(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/"manifest.json").write_text("{}")
            with patch("reconciliar_resultados_intravela_v2.verify") as verify:
                with self.assertRaisesRegex(ValueError,"DEVELOPMENT_MANIFEST_HASH_MISMATCH"):
                    causal_replay(tmp,development_sha="0"*64)
                verify.assert_not_called()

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

