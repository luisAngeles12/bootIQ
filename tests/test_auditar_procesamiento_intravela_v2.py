import unittest
from auditar_procesamiento_intravela_v2 import summarize,stats

def row(asset=None,t=10,p=None):
    r=dict(asset=asset,monotonic_ns=t)
    if p is not None:
        r["processing"]=p
    return r

class Tests(unittest.TestCase):
    def test_legacy(self):
        r=summarize([row()])["total"]
        self.assertEqual(r["missing_processing"],1)
        self.assertIsNone(r["queue_wait"])

    def test_durations_and_groups(self):
        r=summarize([row("A",10,dict(dequeued_ns=1000000010,normalized_ns=1002000010)),
                     row("B",10,dict(dequeued_ns=10,normalized_ns=10)),row("A")])
        self.assertEqual(r["total"]["instrumented"],2)
        self.assertEqual(r["total"]["queue_wait"]["max_ms"],1000)
        self.assertEqual(r["total"]["queue_wait"]["over_1000ms"],0)
        self.assertEqual(r["total"]["receipt_to_normalized"]["over_1000ms"],1)
        self.assertEqual(r["streams"]["A"]["missing_processing"],1)
        self.assertEqual(r["streams"]["A"]["normalization"]["mean_ms"],2)

    def test_invalid(self):
        for p in ({},dict(dequeued_ns=9,normalized_ns=20),dict(dequeued_ns=12,normalized_ns=11)):
            with self.subTest(p=p),self.assertRaisesRegex(ValueError,"INVALID_PROCESSING_ORDER"):
                summarize([row(p=p)])

    def test_percentiles(self):
        r=stats([i*1000000 for i in range(1,101)])
        self.assertEqual((r["p50_ms"],r["p95_ms"],r["p99_ms"]),(50,95,99))

    def test_empty(self):
        self.assertEqual(summarize([])["total"]["records"],0)
        self.assertIsNone(stats([]))

if __name__=="__main__":
    unittest.main()
