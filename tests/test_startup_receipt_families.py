import unittest
from comparar_familias_intravela_desarrollo import startup_receipt_states
from diagnosticar_arranque_intravela_v2 import NS, STREAMS, StartupDiagnostic
T=1796800000*NS

def rows(end, fault_at=None):
    seq=0
    for t in range(end+1):
        for stream in STREAMS:
            seq+=1
            wall=T+t*NS
            yield dict(session="s",sequence=seq,monotonic_ns=t*NS,receive_ns=wall,
                       asset=None if stream=="timeSync" else stream,
                       channel="timeSync" if stream=="timeSync" else "candles-generated",
                       quality=dict(event_ns_candidate=wall-(3*NS if t==fault_at else 0),
                                    timestamp_unit_candidate="ns",duplicate_in_cache=False,out_of_order=False))

class Tests(unittest.TestCase):
    def test_prefix_only_and_recovery(self):
        seq0=89*6+6
        seq1=90*6+1
        seq2=95*6+1
        full=startup_receipt_states(rows(100,95),[seq0,seq1,seq2])
        self.assertEqual(full,{seq0:"NOT_CONFIRMED",seq1:"STABILITY_OBSERVED",seq2:"NOT_CONFIRMED"})
        self.assertEqual(startup_receipt_states(rows(90),[seq0,seq1]),{s:full[s] for s in (seq0,seq1)})
    def test_missing_requested_sequence_fails(self):
        with self.assertRaisesRegex(ValueError,"STARTUP_ENTRY_SEQUENCE_MISSING"):
            startup_receipt_states(rows(2),[999])
    def test_identical_to_terminal_diagnostic(self):
        engine=StartupDiagnostic()
        data=list(rows(95,95))
        for r in data: engine.add(r)
        self.assertEqual(engine.report()["terminal_status"],startup_receipt_states(data,[data[-1]["sequence"]])[data[-1]["sequence"]])
