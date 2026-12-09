"""Inspect stopped captures only. Never repair, promote, delete or merge sessions."""
import argparse
import json
from pathlib import Path
from almacenar_intravela_v2 import verify_sealed_prefix,file_digest

def inspect(path):
    path=Path(path)
    if not path.is_dir():
        raise ValueError("SESSION_DIRECTORY_REQUIRED")
    before={p.name for p in path.iterdir()}
    report=dict(session=path.name,status="RECOVERY_DIAGNOSTIC_ONLY",
                verified_records=0,verified_segments=0,uncommitted_files=[],
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True)
    try:
        m=verify_sealed_prefix(path)
        expected={"manifest.json"}|{s["file"] for s in m["segments"]}
        report.update(capture_state=m["capture_state"],verified_records=m["records"],
                      verified_segments=len(m["segments"]),
                      manifest_sha256=file_digest(path/"manifest.json"))
        extras=before-expected
    except Exception as exc:
        report.update(capture_state="UNVERIFIED",error_type=type(exc).__name__)
        extras=before
    for name in sorted(extras):
        p=path/name
        report["uncommitted_files"].append(dict(file=name,bytes=p.stat().st_size if p.is_file() else None))
    if before!={p.name for p in path.iterdir()}:
        raise RuntimeError("SESSION_CHANGED_DURING_INSPECTION")
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("session")
    print(json.dumps(inspect(p.parse_args().session),indent=2,allow_nan=False))
