"""Offline storage for annotated development V2 records. Single writer per session."""
import gzip
import hashlib
import json
import os
import re
import time
from pathlib import Path
from esquema_intravela_v2 import encode, VERSION
from normalizar_intravela_v2 import Annotator
from recursos_disco_intravela_v2 import DiskBudget

def file_digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def open_segment(path,mode="rb"):
    path=Path(path)
    return gzip.open(path,mode,**({"encoding":"utf-8"} if mode=="rt" else {})) if path.suffix==".gz" else path.open(mode,**({"encoding":"utf-8"} if mode=="rt" else {}))

def compress_sealed(raw,dest,size,sha,level):
    tmp=dest.with_name(dest.name+".part")
    with raw.open("rb") as src,tmp.open("xb") as out:
        with gzip.GzipFile(filename="",fileobj=out,mode="wb",compresslevel=level,mtime=0) as gz:
            for chunk in iter(lambda:src.read(1024*1024),b""):
                gz.write(chunk)
        out.flush()
        os.fsync(out.fileno())
    h=hashlib.sha256()
    n=0
    with gzip.open(tmp,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            n+=len(chunk)
            if n>size:
                raise ValueError("COMPRESSED_EXPANSION_LIMIT")
            h.update(chunk)
    if n!=size or h.hexdigest()!=sha:
        raise ValueError("COMPRESSED_READBACK_MISMATCH")
    meta=dict(stored_bytes=tmp.stat().st_size,stored_sha256=file_digest(tmp))
    os.replace(tmp,dest)
    return meta

# Retry only Windows sharing violations, after the sealed manifest is durable.
# Bounded wait; persistent or unrelated errors remain fatal.
RAW_UNLINK_RETRY_DELAYS=(0.05,0.1,0.2,0.4,0.8)

def unlink_sealed_raw(path):
    for delay in (*RAW_UNLINK_RETRY_DELAYS,None):
        try:
            path.unlink()
            return
        except PermissionError as exc:
            if getattr(exc,"winerror",None)!=32 or delay is None:
                raise
            time.sleep(delay)

def atomic_json(path, value):
    temp=path.with_suffix(".tmp")
    with temp.open("xb") as f:
        f.write(encode(value))
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp,path)

class SegmentWriter:
    def __init__(self,root,session,*,max_records=10000,max_bytes=16*1024*1024,capacity=100000,compression_level=None,disk_budget=None):
        if not isinstance(session,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",session):
            raise ValueError("INVALID_SESSION_NAME")
        if any(type(v) is not int or v<1 for v in (max_records,max_bytes,capacity)):
            raise ValueError("INVALID_STORAGE_LIMIT")
        if compression_level is not None and (type(compression_level) is not int or not 1<=compression_level<=9):
            raise ValueError("INVALID_COMPRESSION_LEVEL")
        self.compression_level=compression_level
        self.annotator=Annotator(session,capacity)
        self.path=Path(root)/session
        self.disk_budget=disk_budget
        self.stored_bytes=0
        self._check_disk()
        self.path.mkdir(parents=True,exist_ok=False)
        self.session=session
        self.max_records=max_records
        self.max_bytes=max_bytes
        self.segments=[]
        self.file=None
        self.closed=False
        self.failed=False
        self.total=0
        self.count=0
        self.bytes=0
        atomic_json(self.path/"manifest.json",self.manifest("INCOMPLETE"))

    def _check_disk(self,raw=0,additional=0,compress=False):
        if self.disk_budget is not None:
            self.disk_budget.check(self.path,stored=self.stored_bytes,raw=raw,
                                   additional=additional,compress=compress)

    def manifest(self,state):
        report=dict(schema=VERSION,status="DEVELOPMENT_ONLY",capture_state=state,
                    session=self.session,max_records=self.max_records,max_bytes=self.max_bytes,
                    segments=list(self.segments),records=self.total,
                    annotation=self.annotator.report(),evaluation_sealed=True,
                    authorizes_trades=False,authorizes_learning=False)
        if self.compression_level is not None:
            report.update(compression="gzip",compression_level=self.compression_level)
        if self.disk_budget is not None:
            report["disk_policy"]=self.disk_budget.policy()
        return report

    def _open(self):
        self.name=f"segment_{len(self.segments)+1:06d}.jsonl"
        self.file=(self.path/(self.name+".part")).open("xb")
        self.hash=hashlib.sha256()
        self.count=self.bytes=0
        self.first=self.last=None

    def _seal(self):
        if self.file is None:
            return
        self._check_disk(raw=self.bytes,compress=self.compression_level is not None)
        self.file.flush()
        os.fsync(self.file.fileno())
        self.file.close()
        self.file=None
        raw=self.path/(self.name+".part")
        entry=dict(file=self.name,records=self.count,bytes=self.bytes,
                   first_sequence=self.first,last_sequence=self.last,sha256=self.hash.hexdigest())
        if self.compression_level is None:
            os.replace(raw,self.path/self.name)
        else:
            entry["file"]+=".gz"
            entry.update(compress_sealed(raw,self.path/entry["file"],self.bytes,
                                         entry["sha256"],self.compression_level))
        self.segments.append(entry)
        self.stored_bytes+=entry.get("stored_bytes",entry["bytes"])
        atomic_json(self.path/"manifest.json",self.manifest("INCOMPLETE"))
        if self.compression_level is not None:
            unlink_sealed_raw(raw)

    def append(self,row):
        if self.closed or self.failed:
            raise RuntimeError("WRITER_UNAVAILABLE")
        try:
            # Rotate before annotation so interim manifests only describe sealed rows.
            if self.file is not None and (self.count>=self.max_records or self.bytes>=self.max_bytes):
                self._seal()
            annotated=self.annotator.add(row)
            data=encode(annotated)
            if len(data)>self.max_bytes:
                raise ValueError("RECORD_TOO_LARGE")
            self._check_disk(raw=self.bytes if self.file is not None else 0,
                             additional=len(data),compress=self.compression_level is not None)
            # Byte limit is a rotation target; one record may cross it.
            if self.file is None:
                self._open()
            if self.file.write(data)!=len(data):
                raise OSError("SHORT_WRITE")
            self.hash.update(data)
            self.bytes+=len(data)
            self.count+=1
            self.total+=1
            if self.first is None:
                self.first=annotated["sequence"]
            self.last=annotated["sequence"]
        except BaseException:
            self.failed=True
            raise

    def finish(self,*,complete=False):
        if self.closed:
            raise RuntimeError("WRITER_CLOSED")
        try:
            if self.failed:
                raise RuntimeError("WRITER_FAILED")
            self._seal()
            state="COMPLETE" if complete and self.total else "INCOMPLETE"
            report=self.manifest(state)
            atomic_json(self.path/"manifest.json",report)
            return report
        finally:
            self.closed=True
            if self.file is not None:
                self.file.close()
                self.file=None

def verify(path):
    return _verify(path,allow_incomplete=False)

def verify_sealed_prefix(path):
    """Read-only verification of the committed prefix; never promotes a session."""
    return _verify(path,allow_incomplete=True)

def _verify(path,*,allow_incomplete):
    path=Path(path)
    m=json.loads((path/"manifest.json").read_text(encoding="utf-8"))
    if (m["schema"]!=VERSION or m["status"]!="DEVELOPMENT_ONLY" or m["capture_state"] not in (("COMPLETE","INCOMPLETE") if allow_incomplete else ("COMPLETE",))
        or m["authorizes_trades"] is not False or m["authorizes_learning"] is not False
        or m["evaluation_sealed"] is not True or m["session"]!=path.name):
        raise ValueError("INVALID_OR_INCOMPLETE_MANIFEST")
    segments=m["segments"]
    compression=m.get("compression")
    if compression not in (None,"gzip") or (compression=="gzip" and
        (type(m.get("compression_level")) is not int or not 1<=m["compression_level"]<=9)):
        raise ValueError("INVALID_COMPRESSION_MANIFEST")
    suffix=".jsonl.gz" if compression=="gzip" else ".jsonl"
    names=[f"segment_{i+1:06d}"+suffix for i in range(len(segments))]
    actual={p.name for p in path.iterdir()}
    expected=set(names+["manifest.json"])
    incomplete=m["capture_state"]=="INCOMPLETE"
    if [s["file"] for s in segments]!=names or not expected<=actual or (not incomplete and actual!=expected):
        raise ValueError("SEGMENT_SET_MISMATCH")
    a=Annotator(m["session"],m["annotation"]["capacity"])
    total=0
    for s in segments:
        h=hashlib.sha256()
        count=size=0
        first=last=None
        p=path/s["file"]
        if compression=="gzip" and (p.stat().st_size!=s["stored_bytes"] or file_digest(p)!=s["stored_sha256"]):
            raise ValueError("COMPRESSED_STORAGE_MISMATCH")
        with open_segment(p) as f:
            while True:
                line=f.readline(min(m["max_bytes"],s["bytes"]-size)+1)
                if not line:
                    break
                h.update(line)
                size+=len(line)
                if size>s["bytes"] or len(line)>m["max_bytes"]:
                    raise ValueError("SEGMENT_EXPANSION_LIMIT")
                r=json.loads(line)
                if encode(r)!=line:
                    raise ValueError("NONCANONICAL_RECORD")
                a.verify_quality(r,r["quality"])
                count+=1
                if first is None:
                    first=r["sequence"]
                last=r["sequence"]
        if (count,size,first,last,h.hexdigest())!=(s["records"],s["bytes"],s["first_sequence"],s["last_sequence"],s["sha256"]) or not count:
            raise ValueError("SEGMENT_INTEGRITY_MISMATCH")
        total+=count
    if (not total and not incomplete) or total!=m["records"] or a.report()!=m["annotation"]:
        raise ValueError("MANIFEST_TOTAL_MISMATCH")
    return m
