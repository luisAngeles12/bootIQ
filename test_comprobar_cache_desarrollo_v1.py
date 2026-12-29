import unittest
from comprobar_cache_desarrollo_v1 import replay_cache
from test_auditar_rechazo_tercios_v1 import history


class CacheReplayTest(unittest.TestCase):
    def fixture(self,strict=True):
        key=("EURUSD-OTC",1440,1)
        f=dict(session="development",manifest_sha256="x",coverage={"windows":10},
               windows=[dict(asset=key[0],minute=key[1],sequence=key[2],strict=strict,history=history())])
        o={key:dict(call_label="DIRECTIONAL_MATCH")}
        return f,o

    def test_reproduce_closed_history_with_orientation(self):
        f,o=self.fixture()
        r=replay_cache(f,o)["hypothesis"]
        self.assertEqual(r["candidates"],1)
        self.assertEqual(r["DIRECTIONAL_MATCH"],1)
        self.assertEqual(r["coverage"],.1)

    def test_receipt_veto(self):
        f,o=self.fixture(False)
        self.assertEqual(replay_cache(f,o)["hypothesis"]["candidates"],0)

    def test_label_not_in_features(self):
        f,o=self.fixture()
        a=replay_cache(f,o)["hypothesis"]
        o[next(iter(o))]["call_label"]="DIRECTIONAL_MISMATCH"
        b=replay_cache(f,o)["hypothesis"]
        self.assertEqual(a["candidates"],b["candidates"])
        self.assertEqual(b["DIRECTIONAL_MATCH"],0)

if __name__=="__main__":unittest.main()
