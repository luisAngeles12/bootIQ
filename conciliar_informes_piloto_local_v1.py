"""Reconcile reported aggregate metadata with original source digests.

No inference that a verified metadata file is an independent market source.
"""
import argparse,json
from collections import Counter
from pathlib import Path
from conciliar_revision_semantica_v1 import check
from auditar_metadatos_temporales_semanticos_v1 import QFLAGS,require_flags,safe_json
from revisar_bloqueos_captura_v1 import digest
from revisar_inventario_pendiente_v1 import safe_relative,PILOT,SHA
from revisar_formatos_legado_v1 import source_session

STATES={"AGGREGATE_ACCEPTED_PILOT_METADATA_VERIFIED":("SEALED_INTRAVELA_DEVELOPMENT","_audit.json"),
        "AGGREGATE_INTERRUPTION_METADATA_VERIFIED":("LOCAL_SEALED_PREFIX","_failure.json")}

def reconcile(inv_raw,clock_raw,sem_raw,pilot_raw,archive_raw=None):
    prior=check(inv_raw,clock_raw,sem_raw)
    i,c,s,p=map(safe_json,(inv_raw,clock_raw,sem_raw,pilot_raw));require_flags(p,QFLAGS)
    if p.get("status")!="PILOT_AGGREGATE_METADATA_REVIEW_ONLY" or p["input_sha256"]!=prior["input_sha256"]:raise ValueError("INPUT_MISMATCH")
    known={x["manifest_sha256"]:x for x in i["sources"]}
    observed={x["path"]:x["sha256"] for x in c["json_review"]}
    expected=[x["path"] for x in s["review"] if x["semantic_status"]=="REVIEW_REQUIRED" and x["original_reason"]=="UNPARSED_RESEARCH_ARTIFACT" and x["path"].endswith(("_audit.json","_failure.json")) and x["path"] in observed]
    if [x["path"] for x in p["review"]]!=expected or len(set(expected))!=len(expected):raise ValueError("REVIEW_SET_MISMATCH")
    verified={}
    for row in p["review"]:
        state=row["semantic_status"];path=row["path"]
        if state=="REVIEW_REQUIRED":
            if set(row)!={"path","semantic_status","diagnostic"}:raise ValueError("PENDING_FIELDS")
            continue
        if state not in STATES or set(row)!={"path","semantic_status","referenced_manifest_sha256","referenced_records","sha256","additional_market_records"}:
            raise ValueError("UNRECOGNIZED_VERDICT")
        if row["sha256"]!=observed[path] or not SHA.fullmatch(row["sha256"]) or type(row["additional_market_records"]) is not int or row["additional_market_records"]!=0:
            raise ValueError("UNBOUND_VERDICT")
        kind,suffix=STATES[state];name=safe_relative(path).name;session=name.removesuffix(suffix);source=known.get(row["referenced_manifest_sha256"])
        if not name.endswith(suffix) or not PILOT.fullmatch(session) or not source or source["kind"]!=kind or source_session(source)!=session or type(row["referenced_records"]) is not int or row["referenced_records"]!=source["records"]:
            raise ValueError("REFERENCE_MISMATCH")
        verified[path]=row
    totals=dict(previous_reported_verified=prior["verified_metadata_reported"],additional_metadata_verified=len(verified),
                total_metadata_reported_or_verified=prior["verified_metadata_reported"]+len(verified),
                remaining_semantic_review=prior["remaining_semantic_review"]-len(verified),formal_inventory_review=prior["formal_inventory_review"],additional_market_records=0)
    if any(type(p[k]) is not int or p[k]!=v for k,v in totals.items()) or p["counts"]!=dict(Counter(x["semantic_status"] for x in p["review"])):
        raise ValueError("SUMMARY_MISMATCH")
    corroborated=0
    if archive_raw is not None:
        reconcile(inv_raw,clock_raw,sem_raw,archive_raw)
        for x in safe_json(archive_raw)["review"]:
            if x["semantic_status"]!="REVIEW_REQUIRED":
                if verified.get(x["path"])!=x:raise ValueError("ARCHIVE_MISMATCH")
                corroborated+=1
    remaining=[dict(path=x["path"],reason=x["original_reason"]) for x in s["review"] if x["semantic_status"]=="REVIEW_REQUIRED" and x["path"] not in verified]
    if len(remaining)!=totals["remaining_semantic_review"]:raise ValueError("REMAINING_MISMATCH")
    return dict(status="LOCAL_PILOT_REPORT_RECONCILED_ONLY",**QFLAGS,
                input_sha256=dict(**prior["input_sha256"],pilot_local_report=digest(pilot_raw)),
                **totals,independently_corroborated_pilot_verdicts=corroborated,
                counts=p["counts"],remaining_reasons=dict(Counter(x["reason"] for x in remaining)),remaining=remaining)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("inventory","clocks","semantic","pilot"):p.add_argument(k,type=Path)
    p.add_argument("--archive-report",type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    r=reconcile(a.inventory.read_bytes(),a.clocks.read_bytes(),a.semantic.read_bytes(),a.pilot.read_bytes(),a.archive_report.read_bytes() if a.archive_report else None)
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k!="remaining"},indent=2))

if __name__=="__main__":main()
