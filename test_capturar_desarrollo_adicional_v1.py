import unittest
from pathlib import Path
from unittest.mock import Mock
from capturar_desarrollo_adicional_v1 import run_once,NAME,PREVIOUS_SHA,KNOWN_MARKET_FLOOR,METADATA_FLOOR
class TestAdditional(unittest.TestCase):
    def setUp(self):
        self.kw=dict(mode="PRACTICE",clock=lambda:METADATA_FLOOR/1e9+120,
            create=Mock(return_value=dict(prior_max_timestamp_ns=KNOWN_MARKET_FLOOR,prior_manifest_sha256=[PREVIOUS_SHA],authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,global_boundary_certified=False,confirmatory_evidence=False)),
            previous=Mock(return_value=dict(status="QUARANTINED_DATA_ONLY",manifest_sha256=PREVIOUS_SHA,archive_envelope_verified=True)),collect=Mock(return_value={"status":"QUARANTINED_DATA_ONLY"}))
    def run_it(self):return run_once(Path("repo"),**self.kw)
    def test_new_fixed_path(self):
        self.run_it();self.kw["collect"].assert_called_once_with(Path("repo")/NAME)
    def test_real_fails(self):
        self.kw["mode"]="REAL"
        with self.assertRaises(ValueError):self.run_it()
        self.kw["collect"].assert_not_called()
    def test_old_clock(self):
        self.kw["clock"]=lambda:METADATA_FLOOR/1e9+60
        with self.assertRaises(ValueError):self.run_it()
        self.kw["collect"].assert_not_called()
    def test_wrong_archive(self):
        self.kw["previous"].return_value["manifest_sha256"]="0"*64
        with self.assertRaises(ValueError):self.run_it()
        self.kw["collect"].assert_not_called()
    def test_missing_bound(self):
        self.kw["create"].return_value["prior_max_timestamp_ns"]=0
        with self.assertRaises(ValueError):self.run_it()
        self.kw["collect"].assert_not_called()
    def test_unsafe_plan(self):
        self.kw["create"].return_value["authorizes_trades"]=True
        with self.assertRaises(ValueError):self.run_it()
        self.kw["collect"].assert_not_called()
if __name__=="__main__":unittest.main()
