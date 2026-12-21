"""Local read-only research source inventory; never opens credentials or broker.

Inspect named research folders and named root artifacts, not arbitrary private
files. Only metadata, counts, hashes and timestamp bounds leave the process.
Unknown formats/incomplete captures remain explicit review blockers.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import stat
from datetime import datetime,timezone
from pathlib import Path

from almacenar_intravela_v2 import verify,verify_sealed_prefix,open_segment,file_digest

NS=10**9
MIN_SEC=946684800 # 2000-01-01, reject index/counter mistaken for epoch
MAX_SEC=4102444800 # 2100-01-01
HASH=re.compile(r"[0-9a-f]{64}")
DIR_PREFIXES=("data_","capturas_","experimentos_","reportes_","historical-","bootiq-")
ROOT_PREFIXES=("historial","operaciones","trazabilidad","backtest","capture_","pilot_","bootiq_captura","practice_")
REVIEW_SUFFIXES=(".json",".jsonl",".jsonl.gz",".zip",".7z",".rar",".parquet",".sqlite",".db",".bak",".part")
TIME_FIELDS=("from","to","end","timestamp","timestamp_utc","time_utc","fecha_utc","datetime_utc",
             "timestamp_inicio","timestamp_fin","timestamp_apertura","timestamp_cierre",
             "fecha_hora","fecha_apertura","fecha_cierre","time","date","fecha","datetime",
             "fecha_apertura_registro_local_utc","fecha_conciliacion_local_utc")
UTC_FIELDS={"timestamp_utc","time_utc","fecha_utc","datetime_utc",
            "fecha_apertura_registro_local_utc","fecha_conciliacion_local_utc"}

# Only public, fixed diagnostic codes: never export arbitrary exception text.
DIAGNOSTIC_CODES=frozenset({
    "NO_SEALED_RECORDS", "UNRESOLVED_TIMEZONE", "INVALID_EPOCH",
    "AMBIGUOUS_DATETIME_PRECISION", "UNRESOLVED_TIMESTAMP",
    "INVALID_CSV_HEADER", "NO_RECOGNIZED_TIMESTAMP", "MALFORMED_CSV_ROW",
    "ROW_WITHOUT_TIMESTAMP", "EMPTY_CSV", "SOURCE_CHANGED",
    "LINK_NOT_ALLOWED", "INVALID_SEGMENT_PATH", "MANIFEST_MISMATCH",
    "INVALID_CANDLE_BOUNDARY", "INVALID_RAW_TIMESTAMP", "SEGMENT_CHANGED",
    "CAPTURE_CHANGED", "INVALID_OR_INCOMPLETE_MANIFEST",
    "INVALID_COMPRESSION_MANIFEST", "SEGMENT_SET_MISMATCH",
})

def diagnostic_reason(prefix, exc):
    result=prefix+":"+type(exc).__name__
    if type(exc) is ValueError and len(exc.args)==1 and isinstance(exc.args[0],str):
        if exc.args[0] in DIAGNOSTIC_CODES:
            result+=":"+exc.args[0]
    return result


def sha(data):return hashlib.sha256(data).hexdigest()


def unsafe_link(path):
    st=path.lstat()
    return path.is_symlink() or bool(getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",1024))


def timestamp_ns(value,field):
    """Integers in unambiguous epoch units or ISO with explicit timezone."""
    t=str(value).strip()
    if re.fullmatch(r"[0-9]+",t):
        n=int(t)
        candidates=[n*m for m in (NS,10**6,10**3,1) if MIN_SEC*NS<=n*m<MAX_SEC*NS]
        if len(candidates)!=1:raise ValueError("INVALID_EPOCH")
        return candidates[0]
    # Permit ISO with zone, or naive ISO only if header explicitly says UTC.
    if not re.search(r"[T ]\d{2}:\d{2}",t) or re.search(r"\.\d{7,}",t):raise ValueError("AMBIGUOUS_DATETIME_PRECISION")
    try:d=datetime.fromisoformat(t.replace("Z","+00:00"))
    except ValueError:raise ValueError("UNRESOLVED_TIMESTAMP") from None
    if d.tzinfo is None:
        if field not in UTC_FIELDS:raise ValueError("UNRESOLVED_TIMEZONE")
        d=d.replace(tzinfo=timezone.utc)
    delta=d.astimezone(timezone.utc)-datetime(1970,1,1,tzinfo=timezone.utc)
    n=(delta.days*86400+delta.seconds)*NS+delta.microseconds*1000
    if not MIN_SEC*NS<=n<MAX_SEC*NS:raise ValueError("INVALID_EPOCH")
    return n


def csv_source(path):
    if unsafe_link(path):raise ValueError("LINK_NOT_ALLOWED")
    before=path.stat();digest=file_digest(path)
    maximum=0;count=0
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames):
            raise ValueError("INVALID_CSV_HEADER")
        fields=[k for k in TIME_FIELDS if k in reader.fieldnames]
        if not fields:raise ValueError("NO_RECOGNIZED_TIMESTAMP")
        candle= "open" in reader.fieldnames and "close" in reader.fieldnames and (
            {"max","min"}<=set(reader.fieldnames) or {"high","low"}<=set(reader.fieldnames))
        for row in reader:
            if None in row or any(v is None for v in row.values()):raise ValueError("MALFORMED_CSV_ROW")
            values={k:timestamp_ns(row[k],k) for k in fields if row.get(k) not in (None,"")}
            if not values:raise ValueError("ROW_WITHOUT_TIMESTAMP")
            # For candle rows without explicit close, reserve one full day
            # beyond the last open as a deliberately conservative boundary.
            # Known exact source hashes retain the verified seed boundary.
            bound=max(values.values())+(86400*NS if candle and not any(k in values for k in ("to","end")) else 0)
            maximum=max(maximum,bound);count+=1
    after=path.stat()
    if not count:raise ValueError("EMPTY_CSV")
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns) or file_digest(path)!=digest:
        raise ValueError("SOURCE_CHANGED")
    return dict(kind="LOCAL_CSV_TIMESTAMP_INVENTORY",manifest_sha256=digest,records=count,max_timestamp_ns=maximum,
                boundary_policy="EXPLICIT_TIMESTAMPS_OR_CANDLE_PLUS_24H")


def capture_source(path):
    if unsafe_link(path) or unsafe_link(path/"manifest.json"):raise ValueError("LINK_NOT_ALLOWED")
    raw=(path/"manifest.json").read_bytes();m=json.loads(raw)
    incomplete=m.get("capture_state")=="INCOMPLETE"
    for seg in m["segments"]:
        name=seg["file"]
        if Path(name).name!=name or unsafe_link(path/name):raise ValueError("INVALID_SEGMENT_PATH")
    if (verify_sealed_prefix(path) if incomplete else verify(path))!=m:
        raise ValueError("MANIFEST_MISMATCH")
    maximum=0;count=0
    for seg in m["segments"]:
        h=hashlib.sha256()
        with open_segment(path/seg["file"]) as f:
            for line in f:
                h.update(line);r=json.loads(line);count+=1
                values=[r["receive_ns"],r["quality"]["event_ns_candidate"]]
                if r["channel"]=="candles-generated":
                    values.extend(c["to"]*NS for c in r["payload"]["candles"].values() if type(c["to"]) is int)
                    if any(type(c["to"]) is not int for c in r["payload"]["candles"].values()):
                        raise ValueError("INVALID_CANDLE_BOUNDARY")
                if any(type(v) is not int or not MIN_SEC*NS<=v<MAX_SEC*NS for v in values):
                    raise ValueError("INVALID_RAW_TIMESTAMP")
                maximum=max(maximum,*values)
        if h.hexdigest()!=seg["sha256"]:raise ValueError("SEGMENT_CHANGED")
    if count!=m["records"] or (path/"manifest.json").read_bytes()!=raw:raise ValueError("CAPTURE_CHANGED")
    if not count:raise ValueError("NO_SEALED_RECORDS")
    return dict(kind="LOCAL_SEALED_PREFIX" if incomplete else "SEALED_INTRAVELA_DEVELOPMENT",
                manifest_sha256=sha(raw),records=count,max_timestamp_ns=maximum,session=m["session"]),incomplete


def load_seed(path):
    data=json.loads(Path(path).read_bytes())
    if data.get("global_boundary_certified") is not False or data.get("authorizes_trades") is not False or data.get("authorizes_learning") is not False:
        raise ValueError("UNSAFE_SEED")
    result={}
    for s in data["sources"]:
        if not HASH.fullmatch(s["manifest_sha256"]) or type(s["max_timestamp_ns"]) is not int or s["manifest_sha256"] in result:
            raise ValueError("INVALID_SEED")
        if not MIN_SEC*NS<=s["max_timestamp_ns"]<MAX_SEC*NS:raise ValueError("INVALID_SEED_BOUNDARY")
        result[s["manifest_sha256"]]=dict(s,provenance="PREVIOUSLY_VERIFIED_SEED")
    return result


def inventory(root,seed,*,progress=None):
    root=Path(root).resolve()
    if not root.is_dir():raise ValueError("ROOT_NOT_DIRECTORY")
    sources=load_seed(seed)
    review=[];seen_paths=set();duplicates=0;read_count=0

    def relative(path):return path.relative_to(root).as_posix()
    def note(path,reason):review.append(dict(path=relative(path),reason=reason))
    def add(path,s):
        nonlocal duplicates,read_count
        read_count+=1
        h=s["manifest_sha256"]
        if h in sources:
            old=sources[h]
            # Same bytes: exact previously verified source takes precedence
            # over fallback 24h padding for generic CSV. Check record count,
            # and exact raw boundary if both are capture manifests.
            if old["records"]!=s["records"] or (s["kind"]!="LOCAL_CSV_TIMESTAMP_INVENTORY" and
                    old["max_timestamp_ns"]!=s["max_timestamp_ns"]):
                note(path,"DUPLICATE_METADATA_MISMATCH")
                return
            duplicates+=1
            old.setdefault("local_copies",[]).append(relative(path))
        else:
            sources[h]=dict(s,source=relative(path),provenance="LOCAL_READ_ONLY_SCAN")
        if progress:progress(read_count)

    def scan_file(path):
        key=relative(path)
        if key in seen_paths:return
        seen_paths.add(key)
        try:
            if unsafe_link(path):note(path,"LINK_SKIPPED");return
            name=path.name.lower()
            if name.endswith(".csv"):
                add(path,csv_source(path))
            elif name.endswith(REVIEW_SUFFIXES) or ".bak_" in name:
                # No arbitrary report/archive/database parsing, no extraction.
                note(path,"UNPARSED_RESEARCH_ARTIFACT")
        except (OSError,ValueError,KeyError,TypeError,UnicodeError,csv.Error,OverflowError) as exc:
            note(path,diagnostic_reason("SOURCE_UNRESOLVED",exc))

    def walk(folder):
        try:
            if unsafe_link(folder):note(folder,"LINK_SKIPPED");return
            m=folder/"manifest.json"
            # Read only manifest in a directory named as the documented raw pilot.
            if folder.name.startswith("pilot_") and m.is_file():
                try:
                    s,incomplete=capture_source(folder);add(folder,s)
                    if incomplete:note(folder,"INCOMPLETE_CAPTURE_UNSEALED_SUFFIX")
                except (OSError,ValueError,KeyError,TypeError,UnicodeError,OverflowError) as exc:
                    note(folder,diagnostic_reason("CAPTURE_UNRESOLVED",exc))
                return
            if folder.name.startswith("pilot_") and not m.is_file():
                note(folder,"MISSING_PILOT_MANIFEST")
            for path in sorted(folder.iterdir()):
                if path.name.startswith("."):continue
                if unsafe_link(path):note(path,"LINK_SKIPPED");continue
                if path.is_dir():walk(path)
                elif path.is_file():scan_file(path)
        except OSError as exc:
            note(folder,"DIRECTORY_UNRESOLVED:"+type(exc).__name__)

    for path in sorted(root.iterdir()):
        name=path.name.lower()
        if name.startswith("."):continue
        if name.startswith(DIR_PREFIXES) and path.is_dir():walk(path)
        elif name.startswith(ROOT_PREFIXES+DIR_PREFIXES) and path.is_file():scan_file(path)

    items=sorted(sources.values(),key=lambda s:s["manifest_sha256"])
    maximum=max(s["max_timestamp_ns"] for s in items)
    return dict(status="LOCAL_SOURCE_INVENTORY_REVIEW_REQUIRED",global_boundary_certified=False,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                sources=items,max_timestamp_ns=maximum,local_sources_read=read_count,
                duplicate_copies=duplicates,review=review,needs_review_count=len(review),
                limitations=["Scoped scan of named research artifacts only; other folders/machines not covered",
                             "No credentials, config, raw prices or trade rows exported",
                             "Unparsed sources and interrupted captures require review",
                             "Do not mark global boundary certified solely from this report"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--seed",type=Path,default=Path(__file__).resolve().with_name("inventario-reversion-visible.json"))
    p.add_argument("--output",type=Path,default=Path("inventario_reversion_local.json"))
    a=p.parse_args()
    if a.output.exists():raise FileExistsError("OUTPUT_EXISTS")
    result=inventory(a.root,a.seed,progress=lambda n:print(f"Fuentes verificadas: {n}",file=__import__("sys").stderr,flush=True))
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps({k:result[k] for k in ("status","local_sources_read","duplicate_copies","needs_review_count","max_timestamp_ns","global_boundary_certified")},indent=2))
    print("Informe:",a.output.name)

if __name__=="__main__":main()

