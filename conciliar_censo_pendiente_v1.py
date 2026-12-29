"""Reconcile fresh scoped census with prior evidence. No global certification."""
import argparse,json
from collections import Counter
from pathlib import Path
from conciliar_informes_piloto_local_v1 import reconcile
from conciliar_restos_inventario_v1 import reconcile_rest
from revisar_censo_pendiente_v1 import diff_sources,KEY,SENSITIVE,SAFE_ENUMS,TOKEN
from auditar_metadatos_temporales_semanticos_v1 import QFLAGS,FLAGS,safe_json,require_flags,stamp
from revisar_bloqueos_captura_v1 import digest
from revisar_inventario_pendiente_v1 import SHA

def check_census(ir,cr,sr,pr,br,rr,raw):
    prior=reconcile(ir,cr,sr,pr)
    i,c,b,r,d=map(safe_json,(ir,cr,br,rr,raw))
    reconcile_rest(ir,br,r)
    require_flags(d,QFLAGS)
    if d["status"]!="FRESH_SCOPED_CENSUS_ONLY" or d["input_sha256"]!=dict(**prior["input_sha256"],capture_diagnostic=digest(br),rest_diagnostic=digest(rr)):
        raise ValueError("INPUT_MISMATCH")
    if c["input_sha256"]["capture_diagnostic"]!=digest(br) or c["input_sha256"]["rest_diagnostic"]!=digest(rr):raise ValueError("PRIOR_REST_MISMATCH")
    if (d["prior_metadata_reported"],d["prior_formal_review"],d["prior_remaining_semantic_review"])!=(prior["total_metadata_reported_or_verified"],prior["formal_inventory_review"],prior["remaining_semantic_review"]):
        raise ValueError("PRIOR_COUNTS_MISMATCH")
    fresh=d["fresh_inventory"];require_flags(fresh)
    if fresh["global_boundary_certified"] is not False or fresh["status"]!="LOCAL_SOURCE_INVENTORY_REVIEW_REQUIRED" or fresh["needs_review_count"]!=len(fresh["review"]):raise ValueError("UNSAFE_FRESH_INVENTORY")
    if diff_sources(i,fresh)!=d["source_diff"]:raise ValueError("SOURCE_DIFF_MISMATCH")
    if len({(x["path"],x["reason"]) for x in fresh["review"]})!=len(fresh["review"]):raise ValueError("DUPLICATE_REVIEW")
    for s in fresh["sources"]:
        if not SHA.fullmatch(s["manifest_sha256"]) or type(s["records"]) is not int or s["records"]<0:raise ValueError("INVALID_SOURCE_METADATA")
    max_ns=max(stamp(x["max_timestamp_ns"]) for x in fresh["sources"])
    if max_ns!=fresh["max_timestamp_ns"] or max_ns!=d["fresh_known_market_max_ns"]:raise ValueError("BOUNDARY_MISMATCH")
    if [(x["path"],x["reason"]) for x in d["profiles"]]!=[(x["path"],x["reason"]) for x in prior["remaining"]]:raise ValueError("PROFILE_SET_MISMATCH")
    observed={x["path"]:x["sha256"] for x in c["json_review"]}
    types={"null","bool","integer","number","string","object","array"}
    for x in d["profiles"]:
        state=x["inspection"];p=x["path"]
        if state=="EXACT_JSON_SCHEMA_PROFILE_ONLY":
            if not p.endswith(".json") or observed.get(p)!=x["sha256"] or not SHA.fullmatch(x["sha256"]) or x["root_type"] not in types:raise ValueError("UNBOUND_PROFILE")
            fields=x["top_level_fields"];enums=x["safe_enums"]
            if any(not KEY.fullmatch(k) or SENSITIVE.search(k) or v not in types for k,v in fields.items()) or any(k not in SAFE_ENUMS or fields.get(k)!="string" or not TOKEN.fullmatch(v) for k,v in enums.items()):raise ValueError("INVALID_SCHEMA_PROFILE")
        elif state not in ("REQUIRES_SEPARATE_SEMANTIC_REVIEW","ORIGINAL_BYTES_OR_SCHEMA_UNAVAILABLE"):raise ValueError("INVALID_PROFILE_STATUS")
    if d["profile_counts"]!=dict(Counter(x["inspection"] for x in d["profiles"])):raise ValueError("PROFILE_COUNT_MISMATCH")
    previous={x["path"]:x for x in r["capture_review"]}
    if [x["path"] for x in d["prior_tail_rechecks"]]!=list(previous):raise ValueError("TAIL_SET_MISMATCH")
    for x in d["prior_tail_rechecks"]:
        if type(x["unchanged_observation"]) is not bool:raise ValueError("INVALID_TAIL_CLAIM")
        old=previous[x["path"]]["segments"]
        if x["previous_segment_count"]!=len(old):raise ValueError("TAIL_SEGMENT_MISMATCH")
        if x["unchanged_observation"] and (x["fresh_segment_count"]!=len(old) or x["fresh_observed_rows"]!=sum(y.get("observed_rows",0) for y in old) or x["fresh_unresolved_rows"]!=sum(y.get("unresolved_rows",0) for y in old)):
            raise ValueError("TAIL_COUNT_MISMATCH")
    same=sum(x["unchanged_observation"] for x in d["prior_tail_rechecks"])
    if same!=d["tail_observation_unchanged_count"]:raise ValueError("TAIL_SUMMARY_MISMATCH")
    return dict(status="FRESH_SCOPED_CENSUS_RECONCILED_ONLY",**QFLAGS,input_sha256=dict(**d["input_sha256"],census=digest(raw)),
                source_diff=d["source_diff"],known_market_max_ns=max_ns,local_sources_read_reported=fresh["local_sources_read"],
                formal_inventory_review=len(fresh["review"]),previous_metadata_reported=prior["total_metadata_reported_or_verified"],
                remaining_semantic_review=prior["remaining_semantic_review"],profile_counts=d["profile_counts"],unchanged_tail_observations=same,
                reported_rows_in_unchanged_tails=sum(x["fresh_observed_rows"] for x in d["prior_tail_rechecks"] if x["unchanged_observation"]),
                remaining_reasons=prior["remaining_reasons"],independent_protocol_ready=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("inventory","clocks","semantic","pilot","capture_diagnostic","rest_diagnostic","census"):p.add_argument(k,type=Path)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    r=check_census(*(getattr(a,k).read_bytes() for k in ("inventory","clocks","semantic","pilot","capture_diagnostic","rest_diagnostic","census")))
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()
