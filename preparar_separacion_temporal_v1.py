"""Additional quarantine-only temporal guard; NOT the independent protocol.

Bind original inventory and metadata evidence. Prove a submitted timestamp
interval cannot overlap the *known* sources only. Never certify the global
boundary, schedule a collection, authorize orders, or evaluate outcomes.
"""
import argparse
import json
from pathlib import Path
from revisar_bloqueos_captura_v1 import digest
from auditar_metadatos_temporales_semanticos_v1 import QFLAGS,safe_json,stamp,require_flags
from inventariar_fuentes_reversion_v1 import NS
from revisar_inventario_pendiente_v1 import SHA

def prepare(inventory_raw,semantic_raw):
    inv=safe_json(inventory_raw);sem=safe_json(semantic_raw)
    require_flags(inv);require_flags(sem,QFLAGS)
    if inv.get("global_boundary_certified") is not False or sem.get("status")!="PARTIAL_SEMANTIC_REVIEW_ONLY":
        raise ValueError("UNSAFE_INPUT")
    if sem["input_sha256"]["inventory"]!=digest(inventory_raw):raise ValueError("INVENTORY_HASH_MISMATCH")
    prior=[(r["path"],r["reason"]) for r in inv["review"]]
    reviewed=[(r["path"],r["original_reason"]) for r in sem["review"]]
    if len(set(prior))!=len(prior) or prior!=reviewed or len(prior)!=inv["needs_review_count"] or len(prior)!=sem["formal_inventory_review_count"]:
        raise ValueError("REVIEW_SET_MISMATCH")
    hashes=[s["manifest_sha256"] for s in inv["sources"]]
    if len(set(hashes))!=len(hashes) or not hashes or any(not SHA.fullmatch(h) for h in hashes):
        raise ValueError("INVALID_SOURCE_SET")
    known_max=max(stamp(s["max_timestamp_ns"]) for s in inv["sources"])
    observed=stamp(sem["observed_or_conditional_clock_max_ns"])
    if known_max!=inv["max_timestamp_ns"] or known_max!=sem["known_market_max_ns"] or observed<known_max:
        raise ValueError("BOUNDARY_MISMATCH")
    # Round UP to the next complete UTC minute. Strict greater-than is used
    # for any proposed interval or candle, so even boundary equality fails.
    floor=(observed//(60*NS)+1)*60*NS
    return dict(status="QUARANTINE_TEMPORAL_GUARD_PREPARED",**QFLAGS,
                input_sha256=dict(inventory=digest(inventory_raw),semantic=digest(semantic_raw)),
                known_manifest_sha256=sorted(hashes),known_market_max_ns=known_max,
                observed_or_conditional_clock_max_ns=observed,strictly_after_ns=floor,
                original_review_count=len(prior),independent_protocol_ready=False,
                limitations=["Historical inventory scope is not certified",
                             "Boundary is a known-data safety floor only, not an independent evaluation plan",
                             "A trusted preregistration and original prospective protocol remain required"])

def check_interval(guard,sha,earliest_ns,latest_ns,external_registration_ns):
    require_flags(guard,QFLAGS)
    if guard.get("status")!="QUARANTINE_TEMPORAL_GUARD_PREPARED" or guard.get("independent_protocol_ready") is not False:
        raise ValueError("UNSAFE_GUARD")
    if not SHA.fullmatch(sha) or sha in guard["known_manifest_sha256"]:raise ValueError("CONSUMED_OR_INVALID_MANIFEST")
    start,end,registration=map(stamp,(earliest_ns,latest_ns,external_registration_ns))
    if start<=max(guard["strictly_after_ns"],registration) or end<start:
        raise ValueError("INTERVAL_OVERLAP_OR_NOT_AFTER_REGISTRATION")
    return dict(status="KNOWN_INTERVAL_ONLY_NO_INDEPENDENCE_CERTIFICATION",**QFLAGS,
                independent_protocol_ready=False,manifest_sha256=sha,earliest_ns=start,latest_ns=end,
                external_registration_ns=registration,
                limitations=["Interval and preregistration claims require original external verification",
                             "This function does not inspect capture contents; use frozen protocol preflight on originals"])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("inventory",type=Path);p.add_argument("semantic",type=Path)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    guard=prepare(a.inventory.read_bytes(),a.semantic.read_bytes())
    with a.output.open("x",encoding="utf-8") as f:json.dump(guard,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in guard.items() if k!="known_manifest_sha256"},indent=2))

if __name__=="__main__":main()
