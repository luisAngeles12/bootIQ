"""Offline evidence analysis for captured intravela data.

Development-only. It does not infer pressure, learning, trading outcomes,
latency, or predictive edge.
"""
import gzip
import json
from collections import defaultdict
from pathlib import Path


def leer_segmentos(manifest_path):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("evaluation_sealed") is not True:
        raise ValueError("EVALUATION_NOT_SEELED")
    base = manifest_path.parent
    for segment in manifest.get("segments", []):
        path = base / segment["file"]
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)


def resumir(path):
    por_activo = defaultdict(lambda: {
        "updates": 0,
        "bid_ask_spreads": [],
        "volume_1s": [],
        "one_second_ranges": [],
        "minute_updates": defaultdict(int),
    })
    for row in leer_segmentos(Path(path)):
        if row.get("channel") != "candles-generated":
            continue
        asset = row.get("asset")
        payload = row.get("payload", {})
        bid = payload.get("bid")
        ask = payload.get("ask")
        value = payload.get("value")
        candle = payload.get("candles", {}).get("1")
        if asset is None or not isinstance(bid, (int, float)):
            continue
        if not isinstance(ask, (int, float)):
            continue
        if not isinstance(candle, dict):
            continue
        try:
            spread = float(ask) - float(bid)
            high = float(candle["max"])
            low = float(candle["min"])
            volume = float(candle["volume"])
            minute = int(candle["from"]) // 60
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        g = por_activo[asset]
        g["updates"] += 1
        g["bid_ask_spreads"].append(max(0.0, spread))
        g["volume_1s"].append(volume)
        g["one_second_ranges"].append(max(0.0, high-low))
        g["minute_updates"][minute] += 1

    resultado = {}
    for asset, g in por_activo.items():
        spreads = g["bid_ask_spreads"]
        volumes = g["volume_1s"]
        ranges = g["one_second_ranges"]
        resultado[asset] = {
            "updates": g["updates"],
            "median_spread": (
                sorted(spreads)[len(spreads)//2] if spreads else None
            ),
            "volume_nonzero": sum(v != 0 for v in volumes),
            "median_one_second_range": (
                sorted(ranges)[len(ranges)//2] if ranges else None
            ),
            "minutes_with_updates": len(g["minute_updates"]),
        }
    return resultado


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", nargs="+")
    args = parser.parse_args()
    for manifest in args.manifest:
        print(json.dumps({
            "manifest": manifest,
            "assets": resumir(manifest),
        }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
