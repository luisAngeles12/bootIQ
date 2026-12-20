import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from diagnosticar_desfase_intravela_v2 import audit
from diagnosticar_desfase_intravela_v2 import OffsetDiagnostic, STREAMS, NS

T=1796800000*NS
def feed(e,begin,end,offsets,absent=(),clock_shift=0,flagged=()):
    seq=e.records
    for t in range(begin,end):
        for stream in STREAMS:
            if stream in absent:
                continue
            seq+=1
            wall=T+t*NS+clock_shift
            e.add(dict(session="test",sequence=seq,monotonic_ns=t*NS,receive_ns=wall,
                asset=None if stream=="timeSync" else stream,
                channel="timeSync" if stream=="timeSync" else "candles-generated",
                quality=dict(event_ns_candidate=wall-offsets.get(stream,0),
                    timestamp_unit_candidate="ns",duplicate_in_cache=stream in flagged,
                    out_of_order=False)))

class Tests(unittest.TestCase):
    def test_common_positive_and_negative_not_latency(self):
        e=OffsetDiagnostic()
        feed(e,0,5,dict.fromkeys(STREAMS,3*NS))
        feed(e,5,10,dict.fromkeys(STREAMS,-3*NS))
        feed(e,10,11,{})
        r=e.report(True)
        self.assertEqual(r["closed_bin_counts"],{"COMMON_POSITIVE":1,"COMMON_NEGATIVE":1})
        self.assertEqual(r["bins"][0]["signed_median_ns"]["timeSync"],3*NS)
        self.assertEqual(r["bins"][1]["signed_median_ns"]["timeSync"],-3*NS)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])

    def test_partial_divergence(self):
        e=OffsetDiagnostic()
        feed(e,0,6,{"timeSync":3*NS})
        self.assertEqual(e.report()["closed_bin_counts"],{"DIVERGENT_OR_PARTIAL":1})

    def test_missing_stream(self):
        e=OffsetDiagnostic()
        feed(e,0,6,{},absent=("timeSync",))
        self.assertEqual(e.report()["closed_bin_counts"],{"INSUFFICIENT_STREAM_COVERAGE":1})

    def test_flagged_does_not_contribute(self):
        e=OffsetDiagnostic()
        feed(e,0,6,{},flagged=("timeSync",))
        r=e.report()
        self.assertEqual(r["closed_bin_counts"],{"INSUFFICIENT_STREAM_COVERAGE":1})
        self.assertEqual(r["streams"]["timeSync"]["excluded_unresolved_or_flagged"],6)

    def test_partial_not_closed_and_clock_step(self):
        e=OffsetDiagnostic()
        feed(e,0,4,{})
        self.assertEqual(e.report()["closed_bin_counts"],{})
        feed(e,4,6,{},clock_shift=NS)
        r=e.report(True)
        self.assertEqual(r["local_clock_steps"],1)
        self.assertEqual(r["bins"][0]["local_clock_steps"],1)
        self.assertEqual(r["closed_bin_counts"],{"MEDIANS_WITHIN_BAND":1})

    def test_skipped_bins(self):
        e=OffsetDiagnostic()
        feed(e,0,3,{})
        feed(e,20,21,{})
        r=e.report()
        self.assertEqual(r["skipped_empty_bins"],3)
        self.assertEqual(r["global_gaps"],1)
        self.assertEqual(r["closed_bin_counts"],{"MEDIANS_WITHIN_BAND":1})

    def test_threshold_inclusive(self):
        e=OffsetDiagnostic()
        feed(e,0,6,dict.fromkeys(STREAMS,-2*NS))
        self.assertEqual(e.report()["closed_bin_counts"],{"MEDIANS_WITHIN_BAND":1})

    def test_hash_mismatch_stops_before_reading_segments(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"manifest.json").write_text("{}")
            with patch("diagnosticar_desfase_intravela_v2.verify") as verify:
                with self.assertRaisesRegex(ValueError,"HASH_MISMATCH"):
                    audit(p,"0"*64)
                verify.assert_not_called()

    def test_noncausal_sequence_rejected(self):
        e=OffsetDiagnostic()
        feed(e,0,2,{})
        with self.assertRaisesRegex(ValueError,"INVALID_CAUSAL_ORDER"):
            feed(e,0,1,{})
