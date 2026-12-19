import json
import tempfile
import unittest
from pathlib import Path

from analizar_evidencia_intravela_v2 import leer_segmentos, resumir


class EvidenciaIntravelaTests(unittest.TestCase):
    def write_capture(self):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        rows = [
            {
                "channel": "candles-generated",
                "asset": "EURUSD-OTC",
                "payload": {
                    "bid": 1.10,
                    "ask": 1.11,
                    "value": 1.105,
                    "candles": {"1": {
                        "from": 100,
                        "max": 1.106,
                        "min": 1.104,
                        "volume": 0,
                    }},
                },
            },
            {
                "channel": "candles-generated",
                "asset": "EURUSD-OTC",
                "payload": {
                    "bid": 1.12,
                    "ask": 1.13,
                    "value": 1.125,
                    "candles": {"1": {
                        "from": 101,
                        "max": 1.126,
                        "min": 1.124,
                        "volume": 0,
                    }},
                },
            },
        ]
        segment = root / "segment.jsonl"
        segment.write_text(
            "".join(json.dumps(row)+"\n" for row in rows),
            encoding="utf-8",
        )
        manifest = root / "manifest.json"
        manifest.write_text(json.dumps({
            "evaluation_sealed": True,
            "segments": [{"file": "segment.jsonl", "records": 2}],
        }), encoding="utf-8")
        return temp, manifest

    def test_reader_requires_seal(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "evaluation_sealed": False,
                "segments": [],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "EVALUATION_NOT_SEELED"):
                resumir(manifest)

    def test_summary(self):
        temp, manifest = self.write_capture()
        with temp:
            rows = list(leer_segmentos(manifest))
            self.assertEqual(len(rows), 2)
            r = resumir(manifest)["EURUSD-OTC"]
            self.assertEqual(r["updates"], 2)
            self.assertEqual(r["volume_nonzero"], 0)
            self.assertEqual(r["minutes_with_updates"], 1)
            self.assertEqual(r["median_spread"], 0.010000000000000009)

    def test_counts_distinct_minute_buckets(self):
        temp, manifest = self.write_capture()
        with temp:
            segment = manifest.parent / "segment.jsonl"
            rows = list(leer_segmentos(manifest))
            rows[0]["payload"]["candles"]["1"]["from"] = 119
            rows[1]["payload"]["candles"]["1"]["from"] = 120
            segment.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            self.assertEqual(resumir(manifest)["EURUSD-OTC"]["minutes_with_updates"], 2)


if __name__ == "__main__":
    unittest.main()
