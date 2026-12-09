"""Offline lossless archive. Original capture remains untouched."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
from almacenar_intravela_v2 import verify, atomic_json

CHUNK=1024*1024

def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(CHUNK),b""):
            h.update(chunk)
    return h.hexdigest()

def expanded(path,limit):
    h=hashlib.sha256()
    n=0
    with gzip.open(path,"rb") as f:
        for chunk in iter(lambda:f.read(CHUNK),b""):
            n+=len(chunk)
            if n>limit:
                raise ValueError("EXPANDED_LIMIT")
            h.update(chunk)
    return n,h.hexdigest()

def verify_archive(source,archive):
    source,archive=Path(source),Path(archive)
    m=verify(source)
    if m.get("compression") is not None:
        raise ValueError("SOURCE_ALREADY_COMPRESSED")
    report=json.loads((archive/"archive.json").read_text(encoding="utf-8"))
    if (report["status"]!="ARCHIVE_VERIFIED" or report["session"]!=m["session"]
        or report["source_manifest_sha256"]!=digest(source/"manifest.json")
        or report["authorizes_trades"] is not False or report["authorizes_learning"] is not False
        or report["evaluation_sealed"] is not True):
        raise ValueError("ARCHIVE_PROVENANCE")
    entries=report["segments"]
    names=[s["file"]+".gz" for s in m["segments"]]
    if [s["file"] for s in entries]!=names or {p.name for p in archive.iterdir()}!=set(names+["archive.json"]):
        raise ValueError("ARCHIVE_FILE_SET")
    total_raw=total_gzip=0
    for s,e in zip(m["segments"],entries):
        p=archive/e["file"]
        if (e["source_sha256"]!=s["sha256"] or e["source_bytes"]!=s["bytes"]
            or digest(p)!=e["gzip_sha256"] or p.stat().st_size!=e["gzip_bytes"]
            or expanded(p,s["bytes"])!=(s["bytes"],s["sha256"])):
            raise ValueError("ARCHIVE_INTEGRITY")
        total_raw+=s["bytes"]
        total_gzip+=e["gzip_bytes"]
    if (total_raw,total_gzip,m["records"])!=(report["source_bytes"],report["gzip_bytes"],report["records"]):
        raise ValueError("ARCHIVE_TOTALS")
    if report["reduction_percent"]!=round(100*(1-total_gzip/total_raw),6):
        raise ValueError("ARCHIVE_RATIO")
    return report

def archive_session(source,root,*,level=6):
    if type(level) is not int or not 1<=level<=9:
        raise ValueError("INVALID_LEVEL")
    source=Path(source).resolve()
    root=Path(root).resolve()
    if root==source or source in root.parents:
        raise ValueError("ARCHIVE_INSIDE_SOURCE")
    m=verify(source)
    if m.get("compression") is not None:
        raise ValueError("SOURCE_ALREADY_COMPRESSED")
    path=root/source.name
    path.mkdir(parents=True,exist_ok=False)
    manifest_hash=digest(source/"manifest.json")
    entries=[]
    for s in m["segments"]:
        name=s["file"]+".gz"
        tmp=path/(name+".part")
        with (source/s["file"]).open("rb") as src, tmp.open("xb") as out:
            with gzip.GzipFile(filename="",fileobj=out,mode="wb",compresslevel=level,mtime=0) as gz:
                for chunk in iter(lambda:src.read(CHUNK),b""):
                    gz.write(chunk)
            out.flush()
            os.fsync(out.fileno())
        if expanded(tmp,s["bytes"])!=(s["bytes"],s["sha256"]):
            raise ValueError("LOSSLESS_CHECK_FAILED")
        dest=path/name
        os.replace(tmp,dest)
        entries.append(dict(file=name,source_bytes=s["bytes"],source_sha256=s["sha256"],
                            gzip_bytes=dest.stat().st_size,gzip_sha256=digest(dest)))
    if verify(source)!=m or digest(source/"manifest.json")!=manifest_hash:
        raise ValueError("SOURCE_CHANGED")
    raw=sum(e["source_bytes"] for e in entries)
    compressed=sum(e["gzip_bytes"] for e in entries)
    report=dict(status="ARCHIVE_VERIFIED",session=m["session"],records=m["records"],
                source_manifest_sha256=manifest_hash,segments=entries,level=level,
                source_bytes=raw,gzip_bytes=compressed,reduction_percent=round(100*(1-compressed/raw),6),
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False)
    atomic_json(path/"archive.json",report)
    return verify_archive(source,path)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("--root",default="data_intravela_archivos_v2")
    p.add_argument("--level",type=int,default=6)
    args=p.parse_args()
    print(json.dumps(archive_session(args.source,args.root,level=args.level),indent=2,allow_nan=False))
