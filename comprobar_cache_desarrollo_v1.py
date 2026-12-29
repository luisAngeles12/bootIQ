"""Reproduce previous fixed outer-third and frozen comparator from split cache.

Only compare replay outputs from consumed sources; no retuning or promotion.
"""
import argparse
import json
from pathlib import Path
from preparar_ventanas_desarrollo_v1 import verify_pair,FLAGS,KNOWN,FIRST_AVAILABLE
from auditar_aceptacion_estructura_v1 import orient
from auditar_rechazo_tercios_v1 import detect,strict_unique,label_summary,RULE
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates


def replay_cache(f,outcomes):
    new=[];old=[]
    for r in f["windows"]:
        h=r["history"];state=diagnosticar_contexto(h)["estado"]
        key=dict(asset=r["asset"],minute=r["minute"],sequence=r["sequence"],strict=r["strict"],regime=state)
        for direction,dest in ((detect(h,state),new),(candidates(h,state)["GEO_FALSA_RUPTURA_2"],old)):
            if direction:dest.append(dict(**key,direction=direction))
    def tagged(rows):
        return [dict(r,label=orient(outcomes[(r["asset"],r["minute"],r["sequence"])]["call_label"],r["direction"])) for r in rows]
    denom=f["coverage"]["windows"]
    return dict(session=f["session"],manifest_sha256=f["manifest_sha256"],coverage=f["coverage"],
                hypothesis=label_summary(tagged(strict_unique(new,RULE["regimes"])),denom),
                reference=label_summary(tagged(strict_unique(old,["MIXTO"])),denom))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("cache",type=Path)
    p.add_argument("previous",type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    old=json.loads(a.previous.read_bytes())
    if old["status"]!="DEVELOPMENT_ONLY" or any(old.get(k) is not v for k,v in FLAGS.items()) or old["rule"]!=RULE:
        raise ValueError("UNSAFE_PRIOR_REPORT")
    bysha={x["manifest_sha256"]:x for x in old["sessions"]}
    if len(old["sessions"])!=2 or set(bysha)!=set(FIRST_AVAILABLE):raise ValueError("WRONG_PRIOR_SESSIONS")
    results=[]
    for path in sorted(a.cache.glob("*.features.json")):
        f,o=verify_pair(path.read_bytes(),path.with_name(path.name.replace(".features.",".outcomes.")).read_bytes())
        r=replay_cache(f,o);sha=r["manifest_sha256"]
        if sha in bysha:
            for k in ("hypothesis","reference"):
                if r[k]!=bysha[sha][k]:raise ValueError("CACHE_REPLAY_DISAGREEMENT")
        results.append(r)
    if len(results)!=3 or {r["manifest_sha256"] for r in results}!=set(KNOWN):raise ValueError("THREE_CONSUMED_SESSIONS_REQUIRED")
    report=dict(status="DEVELOPMENT_ONLY",**FLAGS,reproduced_previous_sessions=2,additional_consumed_sessions=1,sessions=results)
    with a.output.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,allow_nan=False)
    for r in results:print(r["session"],r["hypothesis"]["candidates"],r["hypothesis"]["DIRECTIONAL_MATCH"],r["reference"]["candidates"],r["reference"]["DIRECTIONAL_MATCH"])

if __name__=="__main__":main()
