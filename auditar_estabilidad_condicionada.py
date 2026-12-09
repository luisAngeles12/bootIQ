"""Development-only stability audit; no significance claim from three days."""
import argparse
import json
from collections import defaultdict
from auditar_dependencia_condicionada import contexts, FAMILIES, summarize
from ejecutar_investigacion_prospectiva import load_development
from evaluar_validacion_independiente import day_utc

BLOCK_MINUTES=(30,60,120)
MIN_DAYS=20


def audit(rows):
    rows=list(rows)
    if not rows:
        raise ValueError("EMPTY_CONTEXTS")
    days=sorted({day_utc(r["signal_ts"]) for r in rows})
    reports={}
    for family,levels in FAMILIES.items():
        for level in levels:
            selected=[r for r in rows if r[family]==level]
            s=summarize(selected)
            daily={d:summarize([r for r in selected if day_utc(r["signal_ts"])==d]) for d in days}
            blocks={}
            for minutes in BLOCK_MINUTES:
                grouped=defaultdict(list)
                for r in selected:
                    grouped[r["signal_ts"]//(60*minutes)].append(r)
                stats=[summarize(g) for _,g in sorted(grouped.items())]
                valid=[v for v in stats if v["binary"]]
                if sum(v["binary"] for v in stats)!=s["binary"]:
                    raise ValueError("BLOCK_COVERAGE_MISMATCH")
                blocks[str(minutes)]=dict(blocks=len(stats),binary_blocks=len(valid),
                    persistence_majority=sum(v["same"]>v["opposite"] for v in valid),
                    reversal_majority=sum(v["same"]<v["opposite"] for v in valid),
                    tied=sum(v["same"]==v["opposite"] for v in valid))
            reports[family+":"+level]=dict(overall=s,daily=daily,blocks=blocks,
                persistence_pnl83=(83*s["same"]-100*s["opposite"])/100,
                reversal_pnl83=(83*s["opposite"]-100*s["same"])/100,
                persistence_pnl75=(75*s["same"]-100*s["opposite"])/100,
                reversal_pnl75=(75*s["opposite"]-100*s["same"])/100)
    return dict(status="DEVELOPMENT_ONLY",days=days,contexts=reports,
                context_count=len(reports),directional_hypotheses=2*len(reports),
                inference_status="INSUFFICIENT_DAYS" if len(days)<MIN_DAYS else "NOT_IMPLEMENTED",
                p_values=None,adjusted_p_values=None,
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Synchronized blocks are descriptive, not independent trials",
                             "No formal significance or multiplicity inference implemented",
                             "Payout assumes FLAT zero and MISSING unresolved; simultaneous assets counted",
                             "No candidate promotion"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    args=p.parse_args()
    print(json.dumps(audit(contexts(load_development(args.source))),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
