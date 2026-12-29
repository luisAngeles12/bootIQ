"""Observed temporal envelopes for exact previously reported bytes.

Naive timestamps are not converted to UTC. A conditional +24h upper envelope
is reported separately, assuming a civil offset within +/-24h. The round
bucket is interpreted conditionally for 60-second candles (bot.py uses
CANDLE_TIME from config); neither observation certifies global chronology.
"""
import argparse
from collections import Counter
import csv
from datetime import datetime,timezone
import io
import json
from pathlib import Path
import zipfile
import zlib
from consolidar_evidencia_inventario_v1 import consolidate
from revisar_formatos_legado_v1 import read_file,read_member,inspect_zip,MAX_MANIFEST,MAX_ZIP
from revisar_bloqueos_captura_v1 import locate,digest
from inventariar_fuentes_reversion_v1 import timestamp_ns,TIME_FIELDS,MIN_SEC,MAX_SEC,NS

ABS_FIELDS=set(TIME_FIELDS)|{"receive_ns","event_ns_candidate","max_timestamp_ns","prior_max_timestamp_ns",
    "timestamp_ns","timestamp_ms","started_at","ended_at","created_at","updated_at","utc_start","utc_end",
    "start_utc","end_utc","fecha_registro_utc","fecha_cierre_utc","fecha_apertura_utc"}
EVENTS={"INICIO","CANDIDATA","DESCARTADA","OMITIDA_PREANALISIS","ANALISIS_VALIDADO"}


def clock_stats(pairs):
    counts=Counter();exact=None;conditional=None
    for k,v in pairs:
        if v is None or v=="":continue
        try:t=timestamp_ns(v,k)
        except (ValueError,TypeError,OverflowError) as e:
            if e.args==("UNRESOLVED_TIMEZONE",):
                try:n=timestamp_ns(v,"timestamp_utc")
                except (ValueError,TypeError,OverflowError):
                    counts["unresolved_timestamp_cells"]+=1
                else:
                    conditional=max(n+86400*NS,conditional or 0)
                    counts["naive_civil_cells"]+=1
            else:counts["unresolved_timestamp_cells"]+=1
        else:
            exact=max(t,exact or 0);counts["explicit_timestamp_cells"]+=1
    return dict(counts=dict(counts),max_explicit_timestamp_ns=exact,
                conditional_naive_upper_ns=conditional,
                conditional_policy="LOCAL_ISO_ASSUMING_ABSOLUTE_UTC_OFFSET_AT_MOST_24H")


def date_pairs(obj):
    pending=[obj];nodes=0
    while pending:
        nodes+=1
        if nodes>2000000:raise ValueError("OBJECT_BUDGET")
        x=pending.pop()
        if isinstance(x,list):pending.extend(x)
        elif isinstance(x,dict):
            for k,v in x.items():
                if k in ABS_FIELDS and not isinstance(v,(dict,list)):yield k,v
                if isinstance(v,(dict,list)):pending.append(v)


def profile_json(raw):
    obj=json.loads(raw)
    r=clock_stats(date_pairs(obj))
    return dict(inspection="JSON_CLOCK_FIELDS_OBSERVED_ONLY",**r)


def profile_csv(raw):
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""))
    if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames):raise ValueError("INVALID_CSV_HEADER")
    count=0
    def pairs():
        nonlocal count
        for r in reader:
            if None in r or any(v is None for v in r.values()):raise ValueError("INVALID_CSV_ROW")
            count+=1
            for k in ABS_FIELDS.intersection(r):yield k,r[k]
    d=clock_stats(pairs())
    return dict(inspection="CSV_CLOCK_FIELDS_OBSERVED_ONLY",rows=count,**d)


def shadow(raw):
    total=invalid=consistent=0;run_max=None;bucket_max=None;run_ids=set()
    for line in io.BytesIO(raw):
        if not line.strip():continue
        total+=1
        try:
            r=json.loads(line)
            if (set(r)!={"evento","run_id","intento","vela_ronda","candidato_id"} or r["evento"] not in EVENTS or
                not isinstance(r["run_id"],str) or not r["run_id"].isdigit() or len(r["run_id"])!=19 or
                type(r["intento"]) is not int or r["intento"]<1 or type(r["vela_ronda"]) is not int or
                r["vela_ronda"]<1 or not isinstance(r["candidato_id"],str)):
                raise ValueError("UNKNOWN_SHADOW_SCHEMA")
            start=timestamp_ns(r["run_id"],"timestamp_ns")
            # The producer defines a round as epoch seconds // CANDLE_TIME.
            # Use 60 only as a conditional M1 interpretation, never as proven historical config.
            end=(r["vela_ronda"]+1)*60*NS
            if not MIN_SEC*NS<=end<MAX_SEC*NS:raise ValueError("INVALID_BUCKET")
            run_ids.add(r["run_id"]);run_max=max(start,run_max or 0)
            if end>=start:
                consistent+=1;bucket_max=max(end,bucket_max or 0)
            else:invalid+=1
        except (ValueError,TypeError,KeyError,OverflowError,RecursionError):invalid+=1
    return dict(inspection="SHADOW_CLOCK_SCHEMA_OBSERVED_ONLY",rows=total,
                rows_consistent_with_60_second_bucket=consistent,unresolved_rows=invalid,
                run_count=len(run_ids),max_run_id_timestamp_ns=run_max,
                conditional_m1_bucket_end_ns=bucket_max,conditional_candle_seconds=60)


def checked(root,path,h):
    data=read_file(locate(root,path))
    if digest(data)!=h:raise ValueError("PREVIOUS_BYTES_CHANGED")
    return data


def audit(raw,block_raw,rest_raw,metadata_raw,legacy,root):
    consolidate(raw,block_raw,rest_raw,metadata_raw,legacy)
    root=Path(root).resolve(strict=True)
    b=json.loads(block_raw);m=json.loads(metadata_raw);rest=json.loads(rest_raw)
    reports={r["path"]:r["sha256"] for r in m["review"]+rest["other_review"] if "sha256" in r}
    json_rows=[]
    for path,h in reports.items():
        try:r=profile_json(checked(root,path,h))
        except (ValueError,OSError,TypeError,KeyError,RecursionError,OverflowError):r=dict(inspection="JSON_CLOCK_STILL_UNRESOLVED")
        json_rows.append(dict(path=path,sha256=h,**r))
    time_rows=[]
    for x in b["review"]+legacy["legacy_review"]:
        path=x["path"]
        if "sha256" not in x:continue
        if path=="historial_bot.csv" or ".csv." in path:fn=profile_csv
        elif path=="trazabilidad_rondas_sombra.jsonl":fn=shadow
        elif ".json." in path:fn=profile_json
        else:continue
        try:r=fn(checked(root,path,x["sha256"]))
        except (ValueError,OSError,TypeError,KeyError,RecursionError,OverflowError):r=dict(inspection="LEGACY_CLOCK_STILL_UNRESOLVED")
        time_rows.append(dict(path=path,sha256=x["sha256"],**r))
    # Only the previously observed unique CSV member of the history ZIP.
    for x in legacy["legacy_review"]:
        if x["path"]!="historial_bot.zip":continue
        try:
            p=locate(root,x["path"])
            if p.stat().st_size>MAX_ZIP:raise ValueError("ZIP_LIMIT")
            previous=x["unknown_member_timestamp_profiles"]
            if len(previous)!=1:raise ValueError("UNEXPECTED_ZIP_PROFILE")
            with zipfile.ZipFile(p) as z:
                entries=z.infolist()
                files=[i for i in entries if not i.is_dir()]
                if len(entries)>16 or len(files)!=1 or not files[0].filename.lower().endswith(".csv"):
                    raise ValueError("UNEXPECTED_ZIP_LAYOUT")
                data=read_member(z,files[0])
            if digest(data)!=previous[0]["sha256"]:raise ValueError("PREVIOUS_BYTES_CHANGED")
            r=profile_csv(data);r["member_sha256"]=digest(data)
        except (ValueError,OSError,TypeError,KeyError,RuntimeError,EOFError,zipfile.BadZipFile,zlib.error):r=dict(inspection="LEGACY_CLOCK_STILL_UNRESOLVED")
        time_rows.append(dict(path=x["path"],**r))
    # Characterize the failed context archive without expanding a large archive.
    zip_rows=[]
    for x in legacy["legacy_review"]:
        if x["inspection"]!="LEGACY_STILL_UNRESOLVED" or not x["path"].endswith(".zip"):continue
        try:
            p=locate(root,x["path"]);size=p.stat().st_size
            r=dict(inspection="ZIP_SIZE_DIAGNOSTIC_ONLY",stored_bytes=size,
                   over_previous_limit=size>MAX_ZIP)
            if size<=MAX_ZIP:
                try:
                    known={s["manifest_sha256"]:s for s in json.loads(raw)["sources"]}
                    r["retry"]=inspect_zip(p,known,set(reports.values()))
                except (ValueError,OSError,TypeError,KeyError,RuntimeError,EOFError,zipfile.BadZipFile,zlib.error) as e:
                    allowed={"ZIP_FILE_LIMIT","ZIP_EXPANSION_LIMIT","UNSAFE_ARCHIVE_ENTRY","MEMBER_LIMIT","MEMBER_SIZE_MISMATCH","UNSAFE_PATH","ZIP_CHANGED"}
                    r["failure_code"]=e.args[0] if type(e) is ValueError and len(e.args)==1 and isinstance(e.args[0],str) and e.args[0] in allowed else "OTHER_ARCHIVE_FAILURE"
        except (ValueError,OSError):r=dict(inspection="ZIP_STILL_UNRESOLVED")
        zip_rows.append(dict(path=x["path"],**r))
    return dict(status="CLOCK_OBSERVATION_ONLY",global_boundary_certified=False,authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,resolved_count=0,
                json_counts=dict(Counter(r["inspection"] for r in json_rows)),
                legacy_counts=dict(Counter(r["inspection"] for r in time_rows)),
                json_review=json_rows,legacy_clock_review=time_rows,archive_review=zip_rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("inventory","capture_diagnostic","rest_diagnostic","metadata","legacy"):p.add_argument(n,type=Path)
    p.add_argument("--root",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();inputs={n:getattr(a,n).read_bytes() for n in ("inventory","capture_diagnostic","rest_diagnostic","metadata","legacy")}
    r=audit(inputs["inventory"],inputs["capture_diagnostic"],inputs["rest_diagnostic"],inputs["metadata"],json.loads(inputs["legacy"]),a.root)
    r["input_sha256"]={n:digest(v) for n,v in inputs.items()}
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k not in ("json_review","legacy_clock_review","archive_review")},indent=2))

if __name__=="__main__":main()
