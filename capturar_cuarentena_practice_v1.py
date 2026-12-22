"""One exploratory four-hour PRACTICE quote capture, no orders or scoring.

This is NOT a prospective validation plan. Pending old inventory reviews remain
pending. An accepted capture is quarantined even if temporal checks pass.
"""
import argparse
import json
import re
import stat
import subprocess
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from almacenar_intravela_v2 import atomic_json, verify
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from recoger_reversion_programada_v1 import command, accepted_capture
import validar_reversion_prospectiva_v1 as prior
import validar_complementariedad_prospectiva_v1 as union

ROOT=Path(__file__).resolve().parent
NAME='data_intravela_cuarentena_v1'
NEXT_NAME='data_intravela_cuarentena_v2'
ARCHIVE='bootiq_cuarentena_practice_v1.zip'
FLAGS=dict(authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
           global_boundary_certified=False,confirmatory_evidence=False)


def create(now):
    known=[s for n in (union.SEED,union.REPORTED) for s in json.loads((ROOT/n).read_bytes())['sources']]
    hashes=sorted({s['manifest_sha256'] for s in known}|prior.KNOWN_CONSUMED)
    boundary=max(prior.MIN_KNOWN_BOUNDARY_NS,*(s['max_timestamp_ns'] for s in known))
    start=int(now)-60
    if start*prior.NS<=boundary:raise ValueError('CLOCK_BEFORE_KNOWN_BOUNDARY')
    return dict(protocol='EXPLORATORY_QUARANTINE_V1',**FLAGS,created_at=int(now),
                capture_seconds=prior.CAPTURE_SECONDS,capture_timeout=prior.CAPTURE_TIMEOUT,
                slot=dict(day=datetime.fromtimestamp(start,timezone.utc).date().isoformat(),
                          start=start,end=start+prior.SLOT_HOURS*3600),
                prior_manifest_sha256=hashes,prior_max_timestamp_ns=boundary,
                code_sha256=prior.code_hashes()|union.extra_hashes()|{n:prior.digest((ROOT/n).read_bytes()) for n in (Path(__file__).name,'monitor_intravela_v2.py','recopilar_velas_prospectivas.py','descargar_velas_backtest_practice.py')})


def verify_frozen(plan,path,sha):
    if prior.digest(path.read_bytes())!=sha or create(plan['created_at'])!=plan:
        raise ValueError('QUARANTINE_PLAN_OR_CODE_CHANGED')


def export(root,pilot,sha,plan,receipt):
    pilot=Path(pilot); root=Path(root).resolve()
    if pilot.is_symlink() or root not in pilot.resolve().parents or not re.fullmatch(r'pilot_[0-9a-f]{32}',pilot.name):
        raise ValueError('UNSAFE_CAPTURE_PATH')
    manifest=pilot/'manifest.json'
    if manifest.is_symlink() or prior.digest(manifest.read_bytes())!=sha:raise ValueError('CAPTURE_HASH_MISMATCH')
    m=json.loads(manifest.read_bytes())
    if m['session']!=pilot.name:raise ValueError('SESSION_MISMATCH')
    names=['manifest.json',*(s['file'] for s in m['segments'])]
    for n in names:
        if n!='manifest.json' and not re.fullmatch(r'segment_[0-9]{6}\.jsonl(?:\.gz)?',n):raise ValueError('UNSAFE_SEGMENT')
        if (pilot/n).is_symlink() or not (pilot/n).is_file():raise ValueError('UNSAFE_SEGMENT')
    if verify(pilot)!=m:raise ValueError('MANIFEST_CHANGED')
    raw_plan=(root/'plan.json').read_bytes()
    if prior.digest(raw_plan)!=receipt['plan_sha256'] or json.loads(raw_plan)!=plan:raise ValueError('PLAN_HASH_MISMATCH')
    dest=root/ARCHIVE; tmp=dest.with_suffix('.zip.part')
    # Allowlisted raw files only; no logs, account balances, local paths or credentials.
    if dest.exists():raise FileExistsError('OUTPUT_EXISTS')
    with zipfile.ZipFile(tmp,'x',compression=zipfile.ZIP_STORED) as z:
        z.writestr('plan.json',raw_plan)
        z.writestr('receipt.json',json.dumps(receipt,sort_keys=True,allow_nan=False))
        for n in names:z.write(pilot/n,f'{pilot.name}/{n}')
    with zipfile.ZipFile(tmp) as z:
        if z.testzip() is not None:raise ValueError('EXPORT_CRC_FAILED')
    tmp.rename(dest)
    return dest


def is_link(path):
    st=path.lstat()
    return path.is_symlink() or bool(getattr(st,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',1024))


def existing_archive(root):
    """Check the sealed export envelope without replaying outcomes or rewriting it."""
    archive=root/ARCHIVE
    if is_link(archive) or not archive.is_file() or archive.stat().st_size>160*1024*1024:
        raise ValueError('UNSAFE_EXISTING_ARCHIVE')
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist(); names={i.filename for i in infos}
        if (len(names)!=len(infos) or len(infos)>1027 or sum(i.file_size for i in infos)>160*1024*1024
                or any(i.compress_type!=zipfile.ZIP_STORED or i.flag_bits&1 for i in infos)):
            raise ValueError('INVALID_ARCHIVE_LAYOUT')
        for name in ('plan.json','receipt.json'):
            if z.getinfo(name).file_size>1024*1024:raise ValueError('OVERSIZE_ARCHIVE_METADATA')
        raw=z.read('plan.json'); plan=json.loads(raw); receipt=json.loads(z.read('receipt.json'))
        session=receipt['session']
        if (not re.fullmatch(r'pilot_[0-9a-f]{32}',session) or plan.get('protocol')!='EXPLORATORY_QUARANTINE_V1'
                or receipt.get('status')!='QUARANTINED_DATA_ONLY'
                or any(plan.get(k) is not v or receipt.get(k) is not v for k,v in FLAGS.items())
                or prior.digest(raw)!=receipt['plan_sha256']):
            raise ValueError('INVALID_ARCHIVE_RECEIPT')
        manifest=session+'/manifest.json'
        if z.getinfo(manifest).file_size>1024*1024:raise ValueError('OVERSIZE_MANIFEST')
        raw_manifest=z.read(manifest); m=json.loads(raw_manifest)
        if (prior.digest(raw_manifest)!=receipt['manifest_sha256'] or m['session']!=session
                or m.get('capture_state')!='COMPLETE'):raise ValueError('MANIFEST_MISMATCH')
        segments=[s['file'] for s in m['segments']]
        if (not segments or len(set(segments))!=len(segments)
                or any(not re.fullmatch(r'segment_[0-9]{6}\.jsonl(?:\.gz)?',s) for s in segments)
                or names!={'plan.json','receipt.json',manifest,*(session+'/'+s for s in segments)}
                or z.testzip() is not None):raise ValueError('INVALID_ARCHIVE_CONTENT')
    return dict(status='QUARANTINED_DATA_ONLY',**FLAGS,archive=ARCHIVE,session=session,
                plan_sha256=receipt['plan_sha256'],manifest_sha256=receipt['manifest_sha256'],
                temporal_status=receipt.get('temporal_status'),existing_archive=True,
                archive_envelope_verified=True)


def inspect_existing(root):
    """Never erase or relaunch a nonempty directory. Return actionable metadata only."""
    result=dict(status='EXISTING_CAPTURE_REVIEW_REQUIRED',**FLAGS,
                has_plan=(root/'plan.json').is_file(),has_capture=(root/'capture').exists(),
                has_archive=(root/ARCHIVE).exists(),has_partial_archive=(root/ARCHIVE).with_suffix('.zip.part').exists())
    state=root/'state.json'
    if state.exists():
        try:
            if is_link(state) or state.stat().st_size>64*1024:raise ValueError('UNSAFE_STATE')
            status=json.loads(state.read_bytes()).get('status')
            result['existing_state']=status if status in ('RUNNING','FAILED','INTERRUPTED','QUARANTINED_DATA_ONLY') else 'UNKNOWN'
        except (OSError,ValueError,AttributeError):result['existing_state']='UNREADABLE'
    if result['has_archive']:
        try:return existing_archive(root)
        except (OSError,ValueError,KeyError,TypeError,AttributeError,zipfile.BadZipFile):
            result['archive_envelope_verified']=False
    return result


def capture_once(root,*,clock=time.time,runner=subprocess.run,admit=accepted_capture,check=prior.preflight,bundle=export):
    root=Path(root).absolute()
    # Only a truly empty ordinary folder may be initialized. Never retry a
    # prior attempt or delete, rename or overwrite its artifacts.
    if root.exists() or root.is_symlink():
        if is_link(root) or not root.is_dir():
            return dict(status='UNSAFE_EXISTING_CAPTURE_PATH',**FLAGS)
        if any(root.iterdir()):return inspect_existing(root)
    else:
        root.mkdir(parents=False,exist_ok=False)
    root=root.resolve(); plan=create(clock())
    path=root/'plan.json';atomic_json(path,plan);sha=prior.digest(path.read_bytes())
    state=dict(status='RUNNING',**FLAGS,plan_sha256=sha,started_at=int(clock()))
    state_path=root/'state.json';atomic_json(state_path,state)
    try:
        verify_frozen(plan,path,sha)
        if clock()>plan['slot']['start']+prior.START_GRACE_SECONDS:raise ValueError('START_WINDOW_MISSED')
        dest=root/'capture';dest.mkdir()
        # The child must not block on an interactive console during capture.
        # This local log is never included in exported market data.
        with (root/'supervisor.log').open('xb') as log:
            proc=runner(command(dest),stdout=log,stderr=subprocess.STDOUT,timeout=prior.CAPTURE_TIMEOUT+60,check=False)
        if proc.returncode!=0:raise RuntimeError('SUPERVISOR_EXIT_NONZERO')
        pilot,digest=admit(dest)
        verify_frozen(plan,path,sha)
        try:
            session=check(plan['slot'],pilot,digest,plan['prior_max_timestamp_ns'],set(plan['prior_manifest_sha256']))
            if session!=Path(pilot).name:raise ValueError('SESSION_MISMATCH')
            temporal='KNOWN_BOUNDARY_AND_SLOT_CHECK_PASSED'
        except (ValueError,KeyError,TypeError,OSError):
            # Still export an integrity-verified capture for diagnostics, but
            # never treat a temporal failure as eligible or independent.
            temporal='TEMPORAL_REVIEW_REQUIRED'
        receipt=dict(status='QUARANTINED_DATA_ONLY',**FLAGS,temporal_status=temporal,
                     plan_sha256=sha,manifest_sha256=digest,session=Path(pilot).name,ended_at=int(clock()))
        archive=bundle(root,pilot,digest,plan,receipt)
        state=dict(receipt,archive=archive.name)
    except KeyboardInterrupt:
        state.update(status='INTERRUPTED',ended_at=int(clock()))
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,subprocess.TimeoutExpired) as exc:
        state.update(status='FAILED',error_type=type(exc).__name__,ended_at=int(clock()))
    atomic_json(state_path,state)
    return state


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',action='store_true');p.add_argument('--next',action='store_true',help='New fixed diagnostic directory, never overwrite the original');a=p.parse_args()
    if not a.run:p.error('Explicit --run required (PRACTICE quotes only).')
    from config import MODO_CUENTA
    if MODO_CUENTA!='PRACTICE':raise RuntimeError('PRACTICE_REQUIRED')
    name=NEXT_NAME if a.next else NAME
    if a.next:
        previous=ROOT/NAME/'bootiq_cuarentena_recuperada_v1.zip'
        if not previous.is_file() or is_link(previous):raise RuntimeError('PRIOR_RECOVERY_REQUIRED')
    print('PRACTICE: solo captura de datos (4 horas). No operaciones. No reiniciar si falla.',flush=True)
    print('Progreso guardado en:',Path(name)/'supervisor.log',flush=True)
    with CaptureLock(DEFAULT_LOCK.with_name('.intravela_v2.schedule.lock')):
        result=capture_once(ROOT/name)
    print(json.dumps(result,indent=2,allow_nan=False))
    if result['status']!='QUARANTINED_DATA_ONLY':
        if result['status'] in ('EXISTING_CAPTURE_REVIEW_REQUIRED','UNSAFE_EXISTING_CAPTURE_PATH'):
            print('Carpeta anterior conservada. No se inicio otra captura. Comparte el estado mostrado.')
        raise SystemExit(1)
    print('Archivo para compartir:',Path(name)/result['archive'])

if __name__=='__main__':main()
