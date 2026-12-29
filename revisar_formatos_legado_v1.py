"""Read-only, byte-level duplicate checks and legacy timestamp observations.

No extraction, no recovery, no labels, no global boundary certification.
Only inspect paths enumerated by the previously reconciled reports.
"""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import zipfile
import zlib
from conciliar_restos_inventario_v1 import reconcile_rest
from reconciliar_metadatos_inventario_v1 import reconcile as reconcile_metadata
from revisar_bloqueos_captura_v1 import locate, digest
from revisar_inventario_pendiente_v1 import safe_relative, SHA, PILOT
from inventariar_fuentes_reversion_v1 import timestamp_ns,TIME_FIELDS

MAX_FILE=64*1024*1024
MAX_ZIP=1024*1024*1024
MAX_MEMBER=64*1024*1024
MAX_MEMBERS=2048
MAX_MANIFEST=1024*1024


def read_file(p,cap=MAX_FILE):
    before=p.lstat()
    if not stat.S_ISREG(before.st_mode) or getattr(before,"st_file_attributes",0)&1024 or before.st_size>cap:
        raise ValueError("UNSAFE_FILE")
    with p.open("rb") as f:raw=f.read(cap+1)
    after=p.lstat()
    if len(raw)>cap or (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
        raise ValueError("FILE_CHANGED_OR_LIMIT")
    return raw


def source_session(source):
    """Legacy seed entries may identify the pilot in paths, not a session field."""
    candidates=set()
    for path in [source["source"],*source.get("local_copies",[])]:
        candidates.update(part for part in safe_relative(path).parts if PILOT.fullmatch(part))
    if "session" in source:
        identity=source["session"]
        if not isinstance(identity,str) or not PILOT.fullmatch(identity):
            raise ValueError("INVALID_SEED_SESSION")
        candidates.add(identity)
    if len(candidates)!=1:
        raise ValueError("AMBIGUOUS_SEED_SESSION")
    return next(iter(candidates))


def known_manifest_entries(raw,known):
    h=digest(raw)
    s=known.get(h)
    if not s or s["kind"] not in ("SEALED_INTRAVELA_DEVELOPMENT","LOCAL_SEALED_PREFIX"):
        return None
    m=json.loads(raw)
    if m["session"]!=source_session(s) or m["records"]!=s["records"]:
        raise ValueError("KNOWN_MANIFEST_MISMATCH")
    entries={}
    for seg in m["segments"]:
        name=seg["file"]
        if not re.fullmatch(r"segment_[0-9]{6}\.jsonl(?:\.gz)?",name) or name in entries:
            raise ValueError("INVALID_SEGMENT")
        value=seg["stored_sha256"] if name.endswith(".gz") else seg["sha256"]
        if not SHA.fullmatch(value):raise ValueError("INVALID_SEGMENT_HASH")
        entries[name]=value
    if sum(sg["records"] for sg in m["segments"])!=m["records"]:
        raise ValueError("MANIFEST_COUNT_MISMATCH")
    return entries


def read_member(z,info,cap=MAX_MEMBER):
    if info.file_size>cap:raise ValueError("MEMBER_LIMIT")
    with z.open(info) as f:raw=f.read(cap+1)
    if len(raw)!=info.file_size or len(raw)>cap:raise ValueError("MEMBER_SIZE_MISMATCH")
    return raw


def inspect_zip(p,known,observed):
    before=p.lstat()
    if not stat.S_ISREG(before.st_mode) or getattr(before,"st_file_attributes",0)&1024 or before.st_size>MAX_ZIP:
        raise ValueError("ZIP_FILE_LIMIT")
    with zipfile.ZipFile(p) as z:
        infos=z.infolist()
        if len(infos)>MAX_MEMBERS or sum(i.file_size for i in infos)>MAX_ZIP:raise ValueError("ZIP_EXPANSION_LIMIT")
        files={};seen=set()
        for info in infos:
            name=info.filename
            safe_relative(name.rstrip("/"))
            mode=stat.S_IFMT(info.external_attr>>16)
            if name in seen or info.flag_bits&1 or mode not in (0,stat.S_IFREG,stat.S_IFDIR) or (info.is_dir() and (info.file_size or mode==stat.S_IFREG)) or (not info.is_dir() and mode==stat.S_IFDIR):
                raise ValueError("UNSAFE_ARCHIVE_ENTRY")
            seen.add(name)
            if not info.is_dir():files[name]=info
        # Identify known manifest bytes before accepting any member as its segment.
        expected={};manifest_count=0
        for name,info in files.items():
            if name.rsplit("/",1)[-1]!="manifest.json":continue
            raw=read_member(z,info,MAX_MANIFEST)
            entries=known_manifest_entries(raw,known)
            if entries is None:continue
            manifest_count+=1
            prefix=name[:-len("manifest.json")]
            for leaf,h in entries.items():
                if prefix+leaf in expected:raise ValueError("OVERLAPPING_MANIFEST")
                expected[prefix+leaf]=h
        counts=Counter();matched=set();legacy_profiles=[]
        for name,info in files.items():
            data=read_member(z,info);h=digest(data)
            if name in expected:
                if h!=expected[name]:counts["KNOWN_SEGMENT_MISMATCH"]+=1
                else:counts["EXACT_KNOWN_SEGMENT_BYTES"]+=1;matched.add(name)
            elif h in known:counts["EXACT_KNOWN_SOURCE_BYTES"]+=1
            elif h in observed:counts["EXACT_PREVIOUSLY_OBSERVED_BYTES"]+=1
            else:
                counts["UNKNOWN_MEMBER_BYTES"]+=1
                suffix=Path(name).suffix.lower()
                if suffix in (".csv",".json",".jsonl"):
                    try:legacy_profiles.append(dict(sha256=h,**observe_dates(data,suffix[1:])))
                    except (ValueError,TypeError,KeyError,UnicodeError,RecursionError):
                        legacy_profiles.append(dict(sha256=h,inspection="MEMBER_TIMESTAMP_UNRESOLVED"))
        missing=len(set(expected)-matched)
    after=p.lstat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError("ZIP_CHANGED")
    unknown=counts["UNKNOWN_MEMBER_BYTES"]+counts["KNOWN_SEGMENT_MISMATCH"]
    return dict(inspection="ZIP_MEMBER_BYTES_PROFILED",member_counts=dict(counts),
                file_count=len(files),known_manifest_count=manifest_count,missing_or_mismatched_segments=missing,
                all_members_previously_known_or_observed=bool(files) and not unknown and not missing,
                unknown_member_timestamp_profiles=legacy_profiles)


def raw_segment_digest(raw,compressed):
    if not compressed:return digest(raw)
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        expanded=f.read(MAX_FILE+1)
    if len(expanded)>MAX_FILE:raise ValueError("SEGMENT_EXPANSION_LIMIT")
    return digest(expanded)


def match_segment(root,path,report_hash,inventory):
    p=locate(root,path);raw=read_file(p)
    if digest(raw)!=report_hash:raise ValueError("OBSERVED_SEGMENT_CHANGED")
    target=raw_segment_digest(raw,p.name.endswith((".gz",".gz.part")))
    session=p.parent.name
    matches=[]
    for s in inventory["sources"]:
        if s.get("kind") not in ("SEALED_INTRAVELA_DEVELOPMENT","LOCAL_SEALED_PREFIX"):continue
        if source_session(s)!=session:continue
        for rel in [s["source"],*s.get("local_copies",[])]:
            try:
                manifest=read_file(locate(root,rel+"/manifest.json"),MAX_MANIFEST)
            except (OSError,ValueError):continue
            if digest(manifest)!=s["manifest_sha256"]:continue
            m=json.loads(manifest)
            if m["session"]!=session or m["records"]!=s["records"]:raise ValueError("MANIFEST_MISMATCH")
            for seg in m["segments"]:
                if seg["sha256"]==target:
                    matches.append((s["manifest_sha256"],seg["file"]))
    return dict(inspection="EXACT_KNOWN_RAW_SEGMENT" if matches else "NO_EXACT_RAW_SEGMENT_MATCH",
                matching_segments=[dict(manifest_sha256=h,file=n) for h,n in sorted(set(matches))],
                observed_sha256=report_hash)


def observe_dates(raw,kind):
    max_seen=None;valid=bad=ambiguous=records=0
    fields=set(TIME_FIELDS)
    def observe(k,v):
        nonlocal max_seen,valid,bad,ambiguous
        if v is None or v=="":return
        try:t=timestamp_ns(v,k)
        except ValueError as e:
            if e.args==("UNRESOLVED_TIMEZONE",):ambiguous+=1
            else:bad+=1
        else:
            valid+=1;max_seen=max(t,max_seen) if max_seen is not None else t
    def walk(obj):
        stack=[obj]
        while stack:
            x=stack.pop()
            if isinstance(x,list):stack.extend(x)
            elif isinstance(x,dict):
                for k,v in x.items():
                    if k in fields:observe(k,v)
                    if isinstance(v,(dict,list)):stack.append(v)
    if kind=="csv":
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""))
        if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames):raise ValueError("INVALID_CSV")
        for r in reader:
            if None in r or any(v is None for v in r.values()):raise ValueError("INVALID_CSV_ROW")
            records+=1
            for k in fields.intersection(r):observe(k,r[k])
    elif kind=="json":
        obj=json.loads(raw);records=len(obj) if isinstance(obj,(list,dict)) else 1;walk(obj)
    else:
        for line in io.BytesIO(raw):
            if not line.strip():continue
            records+=1
            try:walk(json.loads(line))
            except (ValueError,RecursionError):bad+=1
    return dict(inspection="LEGACY_TIMESTAMP_OBSERVATION_ONLY",records_or_items=records,
                valid_timestamp_cells=valid,ambiguous_timestamp_cells=ambiguous,
                unresolved_timestamp_or_line_count=bad,observed_max_timestamp_ns=max_seen)


def inspect(raw,block_raw,rest,metadata,root):
    reconcile_rest(raw,block_raw,rest)
    inv=json.loads(raw);reconcile_metadata(inv,metadata)
    root=Path(root).resolve(strict=True)
    known={s["manifest_sha256"]:s for s in inv["sources"]}
    observed={r["sha256"] for r in metadata["review"]+rest["other_review"] if "sha256" in r}
    segments={c["path"]+"/"+s["file"]:s["sha256"] for c in rest["capture_review"] for s in c["segments"]}
    observed.update(segments.values())
    segment_rows=[]
    for path,h in segments.items():
        try:r=match_segment(root,path,h,inv)
        except (OSError,ValueError,TypeError,KeyError,EOFError,zlib.error):r=dict(inspection="SEGMENT_STILL_UNRESOLVED")
        segment_rows.append(dict(path=path,**r,disposition="REVIEW_REQUIRED"))
    other=[]
    for item in rest["other_review"]:
        if item["inspection"]!="FORMAT_REQUIRES_SEMANTIC_REVIEW":continue
        path=item["path"]
        try:
            if path in segments:
                r=next({k:v for k,v in x.items() if k not in ("path","disposition")} for x in segment_rows if x["path"]==path)
            else:
                p=locate(root,path)
                if p.suffix==".zip":r=inspect_zip(p,known,observed)
                else:
                    data=read_file(p);h=digest(data)
                    if h in known:r=dict(inspection="EXACT_KNOWN_SOURCE_BYTES",sha256=h)
                    elif h in observed:r=dict(inspection="EXACT_PREVIOUSLY_OBSERVED_BYTES",sha256=h)
                    elif ".csv." in p.name or ".json." in p.name or p.suffix==".jsonl":
                        kind="csv" if ".csv." in p.name else "json" if ".json." in p.name else "jsonl"
                        r=observe_dates(data,kind);r["sha256"]=h
                    else:r=dict(inspection="UNSUPPORTED_LEGACY_FORMAT",sha256=h)
        except (OSError,ValueError,TypeError,KeyError,OverflowError,RuntimeError,EOFError,zlib.error,zipfile.BadZipFile,RecursionError):
            r=dict(inspection="LEGACY_STILL_UNRESOLVED")
        other.append(dict(path=path,**r,disposition="REVIEW_REQUIRED"))
    return dict(status="LEGACY_DUPLICATE_AND_TIMESTAMP_DIAGNOSTIC_ONLY",global_boundary_certified=False,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,resolved_count=0,
                segment_counts=dict(Counter(x["inspection"] for x in segment_rows)),
                legacy_counts=dict(Counter(x["inspection"] for x in other)),
                segment_review=segment_rows,legacy_review=other)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("inventory","capture_diagnostic","rest_diagnostic","metadata"):p.add_argument(n,type=Path)
    p.add_argument("--root",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();inputs={n:getattr(a,n).read_bytes() for n in ("inventory","capture_diagnostic","rest_diagnostic","metadata")}
    r=inspect(inputs["inventory"],inputs["capture_diagnostic"],json.loads(inputs["rest_diagnostic"]),json.loads(inputs["metadata"]),a.root)
    r["input_sha256"]={n:digest(raw) for n,raw in inputs.items()}
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k not in ("segment_review","legacy_review")},indent=2))

if __name__=="__main__":main()
