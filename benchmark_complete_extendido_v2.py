"""Offline hybrid scale benchmark. All generated data is synthetic.
Historical receipts are mocked; new COMPLETE blocks use actual semantic verification.
No connection, order, learning or independent evaluation.
"""
import hashlib
import json
import shutil
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from bloqueo_intravela_v2 import CaptureLock
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from recuperacion_unificada_offline_v2 import UnifiedOfflineCycle
from esquema_intravela_v2 import normalize
from almacenar_intravela_v2 import SegmentWriter, atomic_json, file_digest
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from recursos_captura_desarrollo_v2 import inventory

def benchmark():
    plan=Plan(start=1796860800,end=1796860800+1920*900,max_attempts=1)
    count=1916
    size=1310000
    records=12650
    with tempfile.TemporaryDirectory(prefix="bootiq_hybrid_scale_") as tmp:
        base=Path(tmp)
        root=base/"dataset"
        lock=base/"pilot.lock"
        if shutil.disk_usage(base).free<plan.min_free_bytes+count*size+2*plan.max_session_bytes:
            raise RuntimeError("INSUFFICIENT_BENCHMARK_DISK")
        j=Journal(root,plan)
        historical={}
        blocks=[]
        # Physical writes, no sparse files or hard links. Identical deterministic
        # bytes are placeholders, NOT valid gzip or market evidence.
        payload=hashlib.shake_256(b"bootiq synthetic benchmark").digest(size)
        for i in range(count):
            start,end=plan.bounds(i)
            p=root/f"block_{i:04d}"
            p.mkdir()
            (p/"placeholder.bin").write_bytes(payload)
            e=dict(first_receive_ns=(start+2)*10**9,last_receive_ns=(end-2)*10**9,
                   records=records,stored_bytes=size,session=f"pilot_{i:032x}",
                   supervisor=f"supervisor_{i:032x}",manifest_sha256=f"{i+1:064x}")
            historical[i]=e
            blocks.append(dict(index=i,bounds=[start,end],state="COMPLETE",
                               reason="SYNTHETIC_PLACEHOLDER",evidence=e))
        j._commit(blocks)
        before=snapshot(root)
        digest=file_digest(j.path)
        clock=[(plan.bounds(count)[0]-2)*10**9]
        real_verified=EvidenceRegistry._verified
        calls={"mock":0,"real":0}
        def verified(reg,i,s,t):
            if i<count:
                calls["mock"]+=1
                if s!=historical[i]["supervisor"]:
                    raise ValueError("HISTORICAL_SUPERVISOR_MISMATCH")
                return dict(historical[i])
            calls["real"]+=1
            return real_verified(reg,i,s,t)
        generated={}
        def producer(path,budget):
            i=int(path.name.split("_")[1])
            begin,end=plan.bounds(i)
            supervisor=path/f"supervisor_{i:032x}"
            dest=supervisor/"attempt_01"
            dest.mkdir(parents=True)
            session=f"pilot_{i:032x}"
            w=SegmentWriter(dest,session,compression_level=6)
            started=clock[0]
            for seq in range(1,records+1):
                recv=(begin+10)*10**9+seq*60000000
                if seq%16==0:
                    message=dict(name="timeSync",msg=recv//10**6)
                else:
                    candles={str(s):dict(**{"from":recv//10**9//s*s},
                                  close=1.1+seq/10000000,open=1.1, min=1.0,max=1.2,
                                  volume=seq) for s in (1,5,10,15,30,60)}
                    message=dict(name="candles-generated",msg=dict(active_id=1,at=recv,
                                 bid=1.1,ask=1.2,value=1.15,candles=candles))
                w.append(normalize(json.dumps(message),ids={"1":"AUDUSD-OTC"},
                         receive_ns=recv,monotonic_ns=seq,session=session,sequence=seq))
            m=w.finish(complete=True)
            flags=dict(authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True)
            atomic_json(dest/(session+"_audit.json"),dict(flags,status="PILOT_ACCEPTED",
                session=session,manifest_sha256=file_digest(w.path/"manifest.json"),
                records=records,balance_initial=0,balance_final=0,
                queue=dict(accepted=records,ignored=0,written=records)))
            clock[0]=(begin+800)*10**9
            atomic_json(supervisor/"supervisor.json",dict(flags,status="ACCEPTED",
                attempts=[dict(attempt=1,directory="attempt_01",started_ns=started,
                               ended_ns=clock[0],outcome="ACCEPTED",returncode=0)]))
            generated[i]=sum(x["stored_bytes"] for x in m["segments"])
            return dict(status="ACCEPTED")
        timings=[]
        with patch.object(EvidenceRegistry,"_verified",verified):
            tick=time.perf_counter()
            with UnifiedOfflineCycle(root,plan,now=lambda:clock[0],expected_progress_sha256=digest,lock_path=lock) as engine:
                initial=time.perf_counter()-tick
                if engine.target!=count or calls!={"mock":count,"real":0}:
                    raise ValueError("INITIAL_MISMATCH")
                for i in range(count,plan.count):
                    clock[0]=(plan.bounds(i)[0]+2)*10**9
                    tick=time.perf_counter()
                    result=engine.step(usage=shutil.disk_usage,synthetic_supervisor=producer)
                    timings.append(dict(index=i,seconds=time.perf_counter()-tick,
                                        compressed_bytes=generated[i]))
                    if result["complete_blocks"]!=i+1:
                        raise ValueError("INCREMENT_MISMATCH")
                clock[0]=plan.end*10**9
                tick=time.perf_counter()
                final=engine.finalize()
                final_seconds=time.perf_counter()-tick
        if calls!={"mock":2*count,"real":12} or final["complete_blocks"]!=1920:
            raise ValueError("FINAL_MISMATCH")
        after=snapshot(root)
        require_unchanged({k:v for k,v in before.items() if k!="progress.json"},
                          {k:v for k,v in after.items() if k.split("/")[0] in
                           {f"block_{i:04d}" for i in range(count)}})
        return dict(status="HYBRID_SYNTHETIC_SCALE_ONLY",historical_mock_blocks=count,
            real_verifier_synthetic_blocks=4,real_verifier_synthetic_records=4*records,
            initial_seconds=initial,complete_steps=timings,final_seconds=final_seconds,
            verification_calls=calls,filesystem_bytes=inventory(root)["stored_bytes"],
            historical_evidence_unchanged=True,clock_simulated=True,
            authorizes_collection=False,authorizes_recovery=False,authorizes_trades=False,
            authorizes_learning=False,coverage_certified=False,evaluation_sealed=True)

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
