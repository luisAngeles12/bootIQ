import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import comparar_familias_intravela_desarrollo as c


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def manifest(self, session, state="COMPLETE"):
        p = self.root / session
        p.mkdir()
        raw = json.dumps(dict(session=session,status="DEVELOPMENT_ONLY",capture_state=state,
            authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True)).encode()
        (p/"manifest.json").write_bytes(raw)
        return dict(path=session,manifest_sha256=hashlib.sha256(raw).hexdigest())

    def plan(self, *items):
        p=self.root/"plan.json"
        p.write_text(json.dumps(dict(purpose="DEVELOPMENT_ONLY",sessions=items)))
        return p

    def report(self, session, minute, match=True):
        windows={}
        day=c.utc_day(minute)
        for size,names in c.FAMILIES.items():
            detectors={n:{str(b):dict(candidates=0,**{k:0 for k in c.LABELS})
                         for b in c.REPLAY_BUDGETS_MS} for n in names}
            label="DIRECTIONAL_MATCH" if match else "DIRECTIONAL_MISMATCH"
            for d in detectors["BASE"].values():
                d["candidates"]=1
                d[label]=1
            windows[str(size)]=dict(coverage={"windows":1,"evaluated":1},
                regimes={"RANGO":1},by_asset={"TEST":{"evaluated":1,"BASE":1}},
                by_utc_day={day:{"windows":1,"evaluated":1}},detectors=detectors,
                signals=[dict(detector="BASE",asset="TEST",minute=minute,
                              labels={str(b):label for b in c.REPLAY_BUDGETS_MS})],
                unique_entry_sequences=1)
        return dict(session=session,market_event_span_ns=[minute*10**9,(minute+59)*10**9],
                    windows=windows)

    def test_reject_incomplete_before_replay(self):
        p=self.plan(self.manifest("a"),self.manifest("b","INCOMPLETE"))
        with patch.object(c,"compare") as compare:
            with self.assertRaisesRegex(ValueError,"UNSAFE_CAPTURE"):
                c.compare_batch(p)
            compare.assert_not_called()

    def test_reject_duplicate_and_bad_hash(self):
        a=self.manifest("a")
        with patch.object(c,"compare") as compare:
            with self.assertRaisesRegex(ValueError,"DUPLICATE_DEVELOPMENT_SESSION"):
                c.compare_batch(self.plan(a,a))
            with self.assertRaisesRegex(ValueError,"DEVELOPMENT_MANIFEST_HASH_MISMATCH"):
                c.compare_batch(self.plan(dict(a,manifest_sha256="0"*64)))
            compare.assert_not_called()

    def test_reject_overlapping(self):
        p=self.plan(self.manifest("a"),self.manifest("b"))
        with patch.object(c,"compare",side_effect=[self.report("a",86400),self.report("b",86400)]):
            with self.assertRaisesRegex(ValueError,"OVERLAPPING_DEVELOPMENT_SESSIONS"):
                c.compare_batch(p)

    def test_aggregate_without_joining(self):
        p=self.plan(self.manifest("a"),self.manifest("b"))
        with patch.object(c,"compare",side_effect=[self.report("a",86400),self.report("b",172800,False)]) as compare:
            result=c.compare_batch(p)
            self.assertEqual(compare.call_count,2)
        self.assertFalse(result["authorizes_trades"])
        for w in result["windows"].values():
            self.assertEqual(w["coverage"]["evaluated"],2)
            self.assertEqual(w["eligible_utc_days"],2)
            self.assertEqual(w["unique_signal_minutes"],2)
            self.assertEqual(w["detectors"]["BASE"]["100"]["DIRECTIONAL_MATCH"],1)
            self.assertEqual(w["detectors"]["BASE"]["100"]["DIRECTIONAL_MISMATCH"],1)
            self.assertEqual(len(w["by_utc_day"]),2)


if __name__ == "__main__":
    unittest.main()
