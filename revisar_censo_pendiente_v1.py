"""One local read-only census of the remaining known research artifacts.

Fresh named-scope inventory, previously observed tail recheck, and redacted
schema fingerprints. No raw quotes, balances, credentials, or trade rows
are exported. A scope census is not global certification.
"""
import argparse,json
from collections import Counter
from pathlib import Path
import re
from conciliar_informes_piloto_local_v1 import reconcile
from auditar_metadatos_temporales_semanticos_v1 import QFLAGS,safe_json
from revisar_bloqueos_captura_v1 import digest,locate
from revisar_formatos_legado_v1 import read_file,MAX_MANIFEST
from inventariar_fuentes_reversion_v1 import inventory
from inspeccionar_restos_inventario_v1 import inspect_remaining
from conciliar_restos_inventario_v1 import reconcile_rest

TOKEN=re.compile(r"[A-Z][A-Z0-9_]{0,63}")
KEY=re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
SENSITIVE=re.compile(r"password|passwd|credential|secret|token|email|cookie|login|authorization|api_key",re.I)
# Only selected producer metadata names can be emitted as values.
SAFE_ENUMS={"status","reason","error_type","outcome","protocol","capture_state","temporal_status"}

def shape(x):
    if x is None:return "null"
    if type(x) is bool:return "bool"
    if type(x) is int:return "integer"
    if type(x) is float:return "number"
    if isinstance(x,str):return "string"
    if isinstance(x,dict):return "object"
    if isinstance(x,list):return "array"
    raise ValueError("UNKNOWN_JSON_TYPE")

def schema(raw):
    obj=safe_json(raw)
    if not isinstance(obj,dict):return dict(root_type=shape(obj),top_level_fields={},safe_enums={})
    keys={k:shape(v) for k,v in obj.items() if KEY.fullmatch(k) and not SENSITIVE.search(k)}
    enums={k:v for k,v in obj.items() if k in SAFE_ENUMS and isinstance(v,str) and TOKEN.fullmatch(v)}
    # Unknown/dynamic key names are counted, not exported.
    return dict(root_type="object",top_level_fields=keys,omitted_key_count=len(obj)-len(keys),safe_enums=enums)

def diff_sources(old,new):
    a={s["manifest_sha256"]:s for s in old["sources"]};b={s["manifest_sha256"]:s for s in new["sources"]}
    if len(a)!=len(old["sources"]) or len(b)!=len(new["sources"]) or not set(a)<=set(b):raise ValueError("SOURCE_SET_CHANGED_OR_LOST")
    for h,s in a.items():
        if any(s[k]!=b[h][k] for k in ("records","max_timestamp_ns","kind")):raise ValueError("PRIOR_SOURCE_MUTATED")
    old_paths={(r["path"],r["reason"]) for r in old["review"]};new_paths={(r["path"],r["reason"]) for r in new["review"]}
    return dict(previous_known_sources=len(a),fresh_known_sources=len(b),new_source_count=len(set(b)-set(a)),
                new_sources=[{k:b[h][k] for k in ("manifest_sha256","kind","records","max_timestamp_ns","source")} for h in sorted(set(b)-set(a))],
                new_review_entries=[dict(path=p,reason=r) for p,r in sorted(new_paths-old_paths)],
                old_review_entries_not_reported_in_fresh_scan=[dict(path=p,reason=r) for p,r in sorted(old_paths-new_paths)])

def run(inv_path,clocks_path,semantic_path,pilot_path,block_path,rest_path,root,*,inventory_fn=inventory,rest_fn=inspect_remaining):
    ir,cr,sr,pr,br,rr=[Path(p).read_bytes() for p in (inv_path,clocks_path,semantic_path,pilot_path,block_path,rest_path)]
    prior=reconcile(ir,cr,sr,pr);old=safe_json(ir);clocks=safe_json(cr);blocks=safe_json(br);rests=safe_json(rr)
    if clocks["input_sha256"]["capture_diagnostic"]!=digest(br) or clocks["input_sha256"]["rest_diagnostic"]!=digest(rr):
        raise ValueError("PRIOR_REST_HASH_MISMATCH")
    reconcile_rest(ir,br,rests)
    root=Path(root).resolve(strict=True)
    # Use the existing scoped read-only inventorier; prior sources remain in
    # the seed even if not found locally today. Never erase review decisions.
    fresh=inventory_fn(root,Path(inv_path),progress=lambda n:print(f"Fuentes leídas: {n}",flush=True))
    source_diff=diff_sources(old,fresh)
    observed={x["path"]:x["sha256"] for x in clocks["json_review"]}
    profiles=[]
    for r in prior["remaining"]:
        name=r["path"];row=dict(path=name,reason=r["reason"],inspection="REQUIRES_SEPARATE_SEMANTIC_REVIEW")
        if name in observed and name.endswith(".json"):
            try:
                data=read_file(locate(root,name),MAX_MANIFEST)
                if digest(data)!=observed[name]:raise ValueError("PREVIOUS_BYTES_CHANGED")
                row.update(inspection="EXACT_JSON_SCHEMA_PROFILE_ONLY",sha256=observed[name],**schema(data))
            except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError,UnicodeError) as exc:
                row["inspection"]="ORIGINAL_BYTES_OR_SCHEMA_UNAVAILABLE"
                row["diagnostic"]=str(exc) if isinstance(exc,ValueError) and TOKEN.fullmatch(str(exc)) else "UNRESOLVED"
        profiles.append(row)
    # Re-read tails without promoting data or exporting rows. This catches
    # changed originals since the earlier census.
    fresh_rest=rest_fn(ir,blocks,root)
    previous={r["path"]:r for r in rests["capture_review"]}
    current={r["path"]:r for r in fresh_rest["capture_review"]}
    tail_checks=[]
    for path,r in previous.items():
        now=current.get(path);equal=now==r
        tail_checks.append(dict(path=path,unchanged_observation=equal,
                                previous_segment_count=len(r["segments"]),
                                fresh_segment_count=len(now["segments"]) if now else None,
                                fresh_observed_rows=sum(x.get("observed_rows",0) for x in now["segments"]) if now else None,
                                fresh_unresolved_rows=sum(x.get("unresolved_rows",0) for x in now["segments"]) if now else None))
    return dict(status="FRESH_SCOPED_CENSUS_ONLY",**QFLAGS,input_sha256=dict(**prior["input_sha256"],capture_diagnostic=digest(br),rest_diagnostic=digest(rr)),
                prior_metadata_reported=prior["total_metadata_reported_or_verified"],
                prior_formal_review=prior["formal_inventory_review"],prior_remaining_semantic_review=prior["remaining_semantic_review"],
                source_diff=source_diff,fresh_known_market_max_ns=fresh["max_timestamp_ns"],
                fresh_inventory=fresh,profiles=profiles,profile_counts=dict(Counter(x["inspection"] for x in profiles)),
                prior_tail_rechecks=tail_checks,tail_observation_unchanged_count=sum(x["unchanged_observation"] for x in tail_checks),
                limitations=["Named research paths only, not a global or multi-device inventory",
                             "Schema fingerprints are not semantic verification",
                             "No unsealed capture is promoted; old pending reviews retained",
                             "No raw prices, trade rows or credentials exported"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("inventory","clocks","semantic","pilot","capture_diagnostic","rest_diagnostic"):p.add_argument(k,type=Path)
    p.add_argument("--root",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise FileExistsError("OUTPUT_EXISTS")
    r=run(a.inventory,a.clocks,a.semantic,a.pilot,a.capture_diagnostic,a.rest_diagnostic,a.root)
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k not in ("fresh_inventory","profiles","prior_tail_rechecks")},indent=2))

if __name__=="__main__":main()
