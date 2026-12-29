import tempfile
from pathlib import Path
import unittest
from contrastar_rechazo_tercios_m1_v1 import exclude_overlaps,load,screen
from test_auditar_rechazo_tercios_v1 import history

def series(name,times,asset="EURUSD-OTC"):
    return dict(archive=name,asset=asset,sha256=name,bars=[dict({"from":t}) for t in times])

class HistoricalTest(unittest.TestCase):
    def test_overlap_excluded_from_both(self):
        a,b=list(exclude_overlaps([series("a",[60,120,180]),series("b",[120,180,240])]))
        self.assertEqual([x["from"] for x in a["bars"]],[60])
        self.assertEqual([x["from"] for x in b["bars"]],[240])
        self.assertEqual(a["excluded_overlap"]+b["excluded_overlap"],4)
    def test_other_asset_not_overlap(self):
        a,b=list(exclude_overlaps([series("a",[60,120]),series("b",[60,120],"GBPUSD-OTC")]))
        self.assertEqual(len(a["bars"])+len(b["bars"]),4)
    def test_unknown_archive_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"unknown.zip";p.write_bytes(b"")
            with self.assertRaisesRegex(ValueError,"UNKNOWN_DEVELOPMENT_ARCHIVE"):load(p,set())
    def test_changed_known_archive_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"data_backtest_oos.zip";p.write_bytes(b"")
            with self.assertRaisesRegex(ValueError,"ARCHIVE_HASH_MISMATCH"):load(p,set())
    def test_gap_not_scored(self):
        bars=history();bars.append(dict(bars[-1],**{"from":1500,"end":1560}))
        n,o,c=screen(dict(bars=bars,asset="EURUSD-OTC",archive="a"))
        self.assertEqual((n,o,dict(c)),([],[],{}))
if __name__=="__main__":unittest.main()
