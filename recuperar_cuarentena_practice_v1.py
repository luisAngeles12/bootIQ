"""Recover sealed market records from a stopped quarantine capture; no broker calls."""
import argparse
import json
import re
import time
import zipfile
from pathlib import Path

from almacenar_intravela_v2 import verify, verify_sealed_prefix
from bloqueo_intravela_v2 import CaptureLock,DEFAULT_LOCK
import capturar_cuarentena_practice_v1 as q

ARCHIVE='bootiq_cuarentena_recuperada_v1.zip'
LIMIT=160*1024*1024


def ordinary(p,directory=False):
    if q.is_link(p) or not (p.is_dir() if directory else p.is_file()):
        raise ValueError('UNSAFE_RECOVERY_PATH')
    return p


def read(p,limit=1024*1024):
    ordinary(p)
    if p.stat().st_size>limit:raise ValueError('RECOVERY_METADATA_TOO_LARGE')
    raw=p.read_bytes()
    return raw,json.loads(raw)


def unique_dir(parent,pattern):
    ordinary(parent,True)
    found=[x for x in parent.iterdir() if re.fullmatch(pattern,x.name)]
    if len(found)!=1:raise ValueError('RECOVERY_DIRECTORY_NOT_UNIQUE')
    return ordinary(found[0],True)


def inspect(root):
    ordinary(root,True)
    raw,plan=read(root/'plan.json')
    _,state=read(root/'state.json',64*1024)
    if (plan.get('protocol')!='EXPLORATORY_QUARANTINE_V1'
            or any(plan.get(k) is not v or state.get(k) is not v for k,v in q.FLAGS.items())
            or q.prior.digest(raw)!=state['plan_sha256']):
        raise ValueError('ORIGINAL_PLAN_MISMATCH')
    return raw,plan,state


def interruption_summary(root):
    """Allowlisted failure metadata only; never export logs, balances or frames."""
    result=dict(diagnostic_status='REVIEW_REQUIRED')
    try:
        sup=unique_dir(root/'capture',r'supervisor_[0-9a-f]{32}')
        attempt=unique_dir(sup,r'attempt_[0-9]{2}')
        pilot=unique_dir(attempt,r'pilot_[0-9a-f]{32}')
        if (sup/'supervisor.json').exists():
            _,report=read(sup/'supervisor.json')
            attempts=report.get('attempts',[])
            if len(attempts)==1:
                rc=attempts[0].get('returncode')
                if type(rc) is int:result['returncode']=rc
        audit=attempt/(pilot.name+'_audit.json')
        failure=attempt/(pilot.name+'_failure.json')
        result.update(audit_present=audit.exists(),failure_present=failure.exists())
        if audit.exists():
            _,a=read(audit)
            if a.get('session')!=pilot.name:raise ValueError('AUDIT_SESSION_MISMATCH')
            if a.get('status') in ('PILOT_FAILED','PILOT_ACCEPTED','PILOT_REJECTED','PILOT_PENDING'):result['pilot_status']=a['status']
            if a.get('error_type') in ('RuntimeError','ValueError','OSError','PermissionError','KeyboardInterrupt','DiskLimit','TimeoutError','ConnectionError'):
                result['pilot_error_type']=a['error_type']
        if failure.exists():
            _,f=read(failure)
            if f.get('session')!=pilot.name or f.get('status')!='CAPTURE_INTERRUPTED':raise ValueError('FAILURE_SESSION_MISMATCH')
            reason=f.get('reason')
            known={'SESSION_LOST','SESSION_LOST_IDENTITY','PRACTICE_MODE_LOST','CAPTURE_PROCESS_GAP','INVALID_FRAME_TYPE',
                   'OVERSIZE_FRAME_LIMIT','OVERSIZE_FRAME_BACKLOG','QUEUE_FULL','OVERSIZE_FRAME_MALFORMED','OVERSIZE_FRAME_NOT_CATALOG',
                   'INVALID_OR_OVERSIZE_FRAME','DRAIN_TIMEOUT','FINALIZATION_FAILED','UNSUBSCRIBE_FAILED','SESSION_DISK_BUDGET','DISK_FREE_RESERVE'}
            known|={prefix+x for prefix in ('CONSUMER_','CAPTURE_') for x in ('RuntimeError','ValueError','OSError','PermissionError','KeyboardInterrupt','DiskLimit','TimeoutError','ConnectionError','TypeError','KeyError')}
            result['failure_reason']=reason if isinstance(reason,str) and reason in known else 'UNRECOGNIZED_REASON'
            for k in ('accepted','ignored','written','highwater'):
                if type(f.get(k)) is int and f[k]>=0:result[k]=f[k]
            if type(f.get('consumer_alive')) is bool:result['consumer_alive']=f['consumer_alive']
            continuity=f.get('continuity')
            if isinstance(continuity,dict):
                c={}
                for k in ('limit_ns','checks','max_monotonic_ns','max_abs_wall_ns'):
                    if type(continuity.get(k)) is int and continuity[k]>=0:c[k]=continuity[k]
                breach=continuity.get('first_breach')
                if isinstance(breach,dict):
                    first={}
                    for k in ('monotonic_delta_ns','wall_delta_ns'):
                        if type(breach.get(k)) is int:first[k]=breach[k]
                    for k in ('monotonic_exceeded','wall_exceeded'):
                        if type(breach.get(k)) is bool:first[k]=breach[k]
                    for k in ('previous_phase','current_phase'):
                        if breach.get(k) in ('INITIALIZATION','SUBSCRIPTION','CAPTURE_LOOP','DEADLINE','UNSUBSCRIPTION','FINALIZATION'):first[k]=breach[k]
                    c['first_breach']=first
                result['continuity']=c
            # Existing failure reports already contain bounded timing summaries.
            timing=f.get('timing')
            if isinstance(timing,dict):
                result['timing']={k:{j:timing[k][j] for j in ('count','max_ms','slow_count')
                                    if type(timing[k].get(j)) in (int,float) and 0<=timing[k][j]<1e15}
                                  for k in ('session_check','callback_entry_gap','monitor_gap','original_handler','writer_append','queue_wait')
                                  if isinstance(timing.get(k),dict)}
            result['diagnostic_status']='FAILURE_METADATA_AVAILABLE' 
        else:result['diagnostic_status']='NO_FAILURE_SIDECAR'
    except (OSError,ValueError,KeyError,TypeError,AttributeError):pass
    return result


def recover(root,*,clock=time.time):
    root=Path(root).absolute();ordinary(root,True)
    if (root/q.ARCHIVE).exists():return q.existing_archive(root)
    dest=root/ARCHIVE
    if dest.exists():
        ordinary(dest)
        return dict(status='RECOVERY_ARCHIVE_ALREADY_PRESENT',**q.FLAGS,archive=ARCHIVE,
                    note='Previously exported; independent re-verification required.',interruption=interruption_summary(root))
    raw_plan,plan,state=inspect(root)
    sup=unique_dir(root/'capture',r'supervisor_[0-9a-f]{32}')
    attempt=unique_dir(sup,r'attempt_[0-9]{2}')
    if attempt.name!='attempt_01':raise ValueError('UNEXPECTED_ATTEMPT')
    supervisor_status='UNKNOWN'
    if (sup/'supervisor.json').exists():
        _,report=read(sup/'supervisor.json')
        status=report.get('status')
        if status in ('RUNNING','ACCEPTED','STOP_TIMEOUT','STOP_INTERRUPTED','STOP_UNVERIFIED','RETRY_LIMIT','STOP_TOTAL_TIMEOUT'):
            supervisor_status=status
        else:supervisor_status='OTHER_TERMINAL_OR_UNKNOWN'
    pilot=unique_dir(attempt,r'pilot_[0-9a-f]{32}')
    manifest=pilot/'manifest.json';raw,m=read(manifest)
    if m.get('session')!=pilot.name or m.get('capture_state') not in ('COMPLETE','INCOMPLETE'):
        raise ValueError('INVALID_RECOVERY_MANIFEST')
    segments=m['segments']
    if not isinstance(segments,list) or len(segments)>1024:raise ValueError('INVALID_SEGMENT_LIST')
    names=[s['file'] for s in segments]
    if len(set(names))!=len(names) or any(not re.fullmatch(r'segment_[0-9]{6}\.jsonl(?:\.gz)?',n) for n in names):
        raise ValueError('INVALID_SEGMENT_NAMES')
    files=[ordinary(pilot/n) for n in names]
    if sum(p.stat().st_size for p in files)>LIMIT:raise ValueError('RECOVERY_SIZE_LIMIT')
    # Verify the original manifest and its sealed records; never append or
    # salvage a partially written segment. No code version equivalence claim.
    verified=(verify if m['capture_state']=='COMPLETE' else verify_sealed_prefix)(pilot)
    if verified!=m or manifest.read_bytes()!=raw:raise ValueError('MANIFEST_CHANGED')
    evidence=dict(status='RECOVERED_DIAGNOSTIC_ONLY',**q.FLAGS,supervisor_status=supervisor_status,
                  original_state=state['status'] if state['status'] in ('RUNNING','FAILED','INTERRUPTED','QUARANTINED_DATA_ONLY') else 'UNKNOWN',
                  capture_state=m['capture_state'],session=pilot.name,records=m['records'],segments=len(names),
                  plan_sha256=q.prior.digest(raw_plan),manifest_sha256=q.prior.digest(raw),
                  unsealed_suffix_excluded=m['capture_state']=='INCOMPLETE',
                  original_code_equivalence_verified=False,temporal_status='NOT_REVALIDATED',recovered_at=int(clock()))
    if not m['records']:
        return dict(evidence,status='NO_SEALED_RECORDS')
    tmp=dest.with_suffix('.zip.part')
    if tmp.exists():raise ValueError('EXISTING_PARTIAL_RECOVERY_ARCHIVE')
    with zipfile.ZipFile(tmp,'x',compression=zipfile.ZIP_STORED) as z:
        z.writestr('plan.json',raw_plan)
        z.writestr('receipt.json',json.dumps(evidence,sort_keys=True,allow_nan=False))
        z.writestr(pilot.name+'/manifest.json',raw)
        for f in files:z.write(f,pilot.name+'/'+f.name)
    with zipfile.ZipFile(tmp) as z:
        if z.testzip() is not None:raise ValueError('RECOVERY_CRC_FAILED')
    tmp.rename(dest)
    return dict(evidence,archive=ARCHIVE,interruption=interruption_summary(root))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--next",action="store_true");args=p.parse_args()
    name=q.NEXT_NAME if args.next else q.NAME
    # All three cooperative locks must be free; no recovery while a writer,
    # supervisor or original schedule is alive. No config or connection import.
    try:
        with CaptureLock(DEFAULT_LOCK.with_name('.intravela_v2.schedule.lock')):
            with CaptureLock(DEFAULT_LOCK.with_name('.intravela_v2.supervisor.lock')):
                with CaptureLock(DEFAULT_LOCK):
                    result=recover(q.ROOT/name)
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,AttributeError,zipfile.BadZipFile) as exc:
        reason=str(exc) if str(exc) in ('CAPTURE_LOCK_UNAVAILABLE','RECOVERY_DIRECTORY_NOT_UNIQUE','EXISTING_PARTIAL_RECOVERY_ARCHIVE','ORIGINAL_PLAN_MISMATCH') else type(exc).__name__
        result=dict(status='RECOVERY_REVIEW_REQUIRED',**q.FLAGS,reason=reason)
    print(json.dumps(result,indent=2,allow_nan=False))
    if 'archive' in result:print('Archivo para compartir:',Path(name)/result['archive'])
    else:raise SystemExit(1)

if __name__=='__main__':main()
