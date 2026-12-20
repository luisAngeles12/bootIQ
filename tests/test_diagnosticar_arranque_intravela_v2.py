import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from diagnosticar_arranque_intravela_v2 import StartupDiagnostic, audit, NS

EPOCH=1797726300*NS

def row(seq,t,asset="A",offset=0,wall_shift=0,**quality):
    wall=EPOCH+t*NS+wall_shift
    q=dict(event_ns_candidate=wall-offset,timestamp_unit_candidate="ns",
           duplicate_in_cache=False,out_of_order=False)
    q.update(quality)
    return dict(session="test",sequence=seq,monotonic_ns=t*NS,receive_ns=wall,
                asset=asset,channel="timeSync" if asset is None else "candles-generated",quality=q)

class StartupTests(unittest.TestCase):
    def engine(self):
        return StartupDiagnostic(("A","timeSync"))

    def feed(self,e,begin,end,offset=0,missing=False):
        for t in range(begin,end):
            e.add(row(2*t+1,t,offset=offset))
            if not missing:
                e.add(row(2*t+2,t,asset=None,offset=offset))

    def test_requires_three_closed_blocks_no_forward_information(self):
        e=self.engine()
        self.feed(e,0,90)
        self.assertIsNone(e.report()["first_stability_observation"])
        self.feed(e,90,91)
        r=e.report()
        self.assertEqual(r["first_stability_observation"],{"sequence":181,"elapsed_ns":90*NS})
        self.assertEqual(r["counts"],{"CONSISTENT_BLOCK":2,"STABILITY_OBSERVED":1})
        self.assertEqual(r["unfinished_block_records"],2)
        self.assertFalse(r["authorizes_trades"])
        self.assertFalse(r["authorizes_learning"])
        self.assertTrue(r["evaluation_sealed"])

    def test_terminal_status_rejects_fault_in_unclosed_block(self):
        e=self.engine()
        self.feed(e,0,96)
        self.assertEqual(e.report()["terminal_status"],"STABILITY_OBSERVED")
        e.add(row(193,96,offset=3*NS))
        r=e.report()
        self.assertEqual(r["last_closed_status"],"STABILITY_OBSERVED")
        self.assertEqual(r["terminal_status"],"NOT_CONFIRMED")
        self.assertIn("WALL_EVENT_DISAGREEMENT:A",r["unfinished_block_faults"])
        self.assertEqual(r["receipt_span_ns"],96*NS)

    def test_terminal_status_rejects_silent_stream(self):
        e=self.engine()
        self.feed(e,0,91)
        self.feed(e,91,97,missing=True)
        r=e.report()
        self.assertEqual(r["last_closed_status"],"STABILITY_OBSERVED")
        self.assertEqual(r["terminal_status"],"NOT_CONFIRMED")
        self.assertEqual(r["streams_stale_at_last_receipt"],["timeSync"])

    def test_empty_terminal_unconfirmed(self):
        r=self.engine().report()
        self.assertEqual(r["terminal_status"],"NOT_CONFIRMED")
        self.assertEqual(r["receipt_span_ns"],0)

    def test_constant_large_offset_is_not_stable(self):
        e=self.engine()
        self.feed(e,0,150,offset=129*NS)
        self.assertIsNone(e.first)
        self.assertEqual(e.report()["counts"],{"UNSTABLE_BLOCK":4})

    def test_recovery_does_not_relabel_history(self):
        e=self.engine()
        self.feed(e,0,60,offset=129*NS)
        snapshot=e.report()["blocks"][0].copy()
        self.feed(e,60,151)
        self.assertEqual(e.first["elapsed_ns"],150*NS)
        self.assertEqual(e.blocks[0],snapshot)
        self.assertEqual(e.blocks[0]["status"],"UNSTABLE_BLOCK")

    def test_missing_stream_blocks(self):
        e=self.engine()
        self.feed(e,0,121,missing=True)
        self.assertIsNone(e.first)
        self.assertIn("INSUFFICIENT_STREAM_RECORDS:timeSync",e.blocks[0]["reasons"])

    def test_confirmation_receipt_with_fault_does_not_promote(self):
        e=self.engine()
        self.feed(e,0,90)
        e.add(row(181,90,offset=5*NS))
        self.assertIsNone(e.first)
        self.assertIn("WALL_EVENT_DISAGREEMENT:A",e.blocks[-1]["reasons"])

    def test_gap_skips_empty_blocks_and_resets(self):
        e=self.engine()
        self.feed(e,0,90)
        self.feed(e,1000,1001)
        self.assertIsNone(e.first)
        self.assertGreater(e.report()["skipped_empty_blocks"],20)
        self.assertIn("GLOBAL_GAP",e.blocks[-1]["reasons"])

    def test_clock_step_not_hidden(self):
        e=self.engine()
        self.feed(e,0,90)
        e.add(row(181,90,wall_shift=NS))
        self.assertIsNone(e.first)
        self.assertIn("LOCAL_CLOCK_STEP",e.blocks[-1]["reasons"])

    def test_duplicate_unresolved_and_unit_change(self):
        e=self.engine()
        e.add(row(1,0))
        e.add(row(2,1,duplicate_in_cache=True,timestamp_unit_candidate="ms"))
        e.add(row(3,2,event_ns_candidate=None))
        e.add(row(4,30))
        reasons=e.blocks[0]["reasons"]
        self.assertIn("UNIT_CHANGED:A",reasons)
        self.assertIn("DUPLICATE_OR_UNKNOWN:A",reasons)
        self.assertIn("UNRESOLVED_TIMESTAMP:A",reasons)

    def test_order_and_session_rejected(self):
        e=self.engine()
        e.add(row(1,0))
        with self.assertRaises(ValueError):
            e.add(row(1,1))
        with self.assertRaises(ValueError):
            e.add(dict(row(2,1),session="other"))
        with self.assertRaises(ValueError):
            e.add(row(2,1,asset="unknown"))

    def test_hash_and_incomplete_fail_before_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            m=dict(status="DEVELOPMENT_ONLY",capture_state="INCOMPLETE",
                   evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False)
            raw=json.dumps(m).encode()
            (p/"manifest.json").write_bytes(raw)
            with patch("diagnosticar_arranque_intravela_v2.verify",return_value=m) as verify:
                with self.assertRaisesRegex(ValueError,"HASH_MISMATCH"):
                    audit(p,"wrong")
                verify.assert_not_called()
                with self.assertRaisesRegex(ValueError,"UNSAFE_CAPTURE"):
                    audit(p,hashlib.sha256(raw).hexdigest())

if __name__=="__main__":
    unittest.main()
