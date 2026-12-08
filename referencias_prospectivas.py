"""Fixed descriptive controls for offline development V1, not trading policies."""
import argparse
import hashlib
import json
from ejecutar_investigacion_prospectiva import load_development, integrate
from preparar_particiones_prospectivas import FRONTERA, CORTE_DESARROLLO

SEED = 6107
WARMUP = 30
MODELS = ("M0_NEUTRAL", "M1_PERSISTENCE", "M2_REVERSAL", "M3_RECENT_DIRECTION")


def stable_number(text):
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest(), "big")


def choose_common(opportunities):
    # Same ex-ante selection for every control; independent of observed prices.
    return min(opportunities,key=lambda o:(
        stable_number(f"{SEED}:asset:{o.signal_ts}:{o.asset}"),o.asset))


def neutral(o):
    return ("CALL","PUT")[stable_number(f"{SEED}:direction:{o.signal_ts}:{o.asset}")%2]


def reference(name):
    if name not in MODELS:
        raise ValueError("UNKNOWN_REFERENCE")

    def predictor(opportunities,matured):
        o=choose_common(opportunities)
        if name=="M0_NEUTRAL":
            action=neutral(o)
        else:
            # Fixed controls only, not tuned on this dataset.
            h=o.history
            if name=="M3_RECENT_DIRECTION":
                change=h[-1].close-h[-6].close
            else:
                change=h[-1].close-h[-2].close
            if change==0:
                action=neutral(o)
            else:
                action="CALL" if change>0 else "PUT"
                if name=="M2_REVERSAL":
                    action="PUT" if action=="CALL" else "CALL"
        return o.asset,action
    return predictor


def run(candles):
    candles=tuple(candles)
    results={}
    for name in MODELS:
        report=integrate(candles,reference(name),reference("M0_NEUTRAL"),
                         start=FRONTERA,end=CORTE_DESARROLLO,warmup=WARMUP)
        model=report["models"]["candidate"]
        results[name]={
            "overall":model["overall"],
            "flat":model["flat"],
            "missing_selected":model["missing_selected"],
            "full_action_coverage":model["full_action_coverage"],
            "daily":model["daily"],"assets":model["assets"],
            "bootstrap_lower_95":model["bootstrap_lower_95"],
            "delta_pnl_83_vs_m0":report["delta_pnl_83"],
            "delta_pnl_75_vs_m0":report["delta_pnl_75"],
            "paired_day_bootstrap_lower_95":report["paired_day_bootstrap_lower_95"],
            "full_eligible_opportunities":report["full_eligible_opportunities"],
            "missing_outcome_opportunities":report["missing_outcome_opportunities"],
            "common_resolved_selections":report["common"],
            "opposite_resolved_selections":report["opposite"],
        }
        if report["candidate_only"] or report["baseline_only"]:
            raise ValueError("CONTROL_SELECTION_MISMATCH")
    return {"status":"DEVELOPMENT_ONLY","experiment":"fixed_directional_controls_v1",
            "seed":SEED,"warmup":WARMUP,"models":results,
            "evaluation_sealed":True,"authorizes_trades":False,
            "authorizes_learning":False,
            "limitations":["four UTC dates including partial days",
                           "close-to-close hypothetical labels, not fills",
                           "not the production BootIQ selection universe",
                           "no candidate selection or promotion by this module"]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    print(json.dumps(run(load_development(args.source)),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
