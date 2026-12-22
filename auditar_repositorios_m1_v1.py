"""Historical repository-archive portability screen. Data only, no orders.

Read only explicitly named original M1 directories, never config or root trade
logs. Exclude intersections with previous M1 archives and other candidates.
"""
import argparse
import csv
import hashlib
import io
import json
import stat
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from contrastar_archivos_m1 import load_archive, exclude_overlaps, MAX_MEMBER
from cribar_compresion_m1 import validate_bar
from auditar_aproximacion_nivel_v1 import m1

RAW_DIRS=frozenset(('data_backtest','data_backtest_oos','data_backtest_oos3_d6_raw',
                    'data_backtest_oos4_d75_raw','data_backtest_oos_d55'))
MAX_ZIP=128*1024*1024
MAX_RAW=128*1024*1024


def load_repository(path, expected):
    path=Path(path)
    if path.stat().st_size>MAX_ZIP:raise ValueError('REPO_ARCHIVE_LIMIT')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('REPO_ARCHIVE_HASH_MISMATCH')
    sources=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries=[]
        for f in archive.infolist():
            parts=f.filename.split('/')
            if (len(parts)==3 and parts[0]=='bootIQ-bootiq-v3-auditoria'
                    and parts[1] in RAW_DIRS and parts[2].startswith('turbo_') and parts[2].endswith('.csv')):
                mode=(f.external_attr>>16)&0xffff
                if f.is_dir() or stat.S_IFMT(mode) not in (0,stat.S_IFREG) or f.flag_bits&1 or f.file_size>MAX_MEMBER:
                    raise ValueError('INVALID_M1_MEMBER')
                entries.append(f)
        if (not entries or len({f.filename for f in entries})!=len(entries)
                or sum(f.file_size for f in entries)>MAX_RAW):raise ValueError('REPO_MEMBER_SET_INVALID')
        for f in entries:
            data=archive.read(f)
            reader=csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
            fields={'activo','from','open','max','min','close'}
            if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames) or not fields<=set(reader.fieldnames):
                raise ValueError('INVALID_CSV_HEADER')
            asset=None;bars=[]
            for row in reader:
                if None in row or any(v is None for v in row.values()):raise ValueError('MALFORMED_CSV')
                if asset is None:asset=row['activo']
                if not asset or row['activo']!=asset:raise ValueError('MIXED_ASSET')
                t=int(row['from'])
                bar=dict(**{'from':t},end=t+60,open=float(row['open']),high=float(row['max']),low=float(row['min']),close=float(row['close']))
                validate_bar(bar)
                if bars and t<=bars[-1]['from']:raise ValueError('DUPLICATE_OR_UNSORTED_M1')
                bars.append(bar)
            if not bars:raise ValueError('EMPTY_M1_MEMBER')
            sources.append(dict(archive=f.filename.split('/')[1],member=f.filename,asset=asset,
                                sha256=hashlib.sha256(data).hexdigest(),bars=bars))
    return sources


def prepare(prior, candidates):
    if not prior or not candidates:raise ValueError('EMPTY_SOURCE_SET')
    unique={}
    for s in candidates:
        h=s['sha256']
        # Same bytes in two repo snapshots count once; identities must agree.
        if h in unique and (s['asset']!=unique[h]['asset'] or s['bars']!=unique[h]['bars']):raise ValueError('HASH_CONTENT_MISMATCH')
        unique.setdefault(h,s)
    raw=list(unique.values()); by_asset=defaultdict(list)
    for s in prior:by_asset[s['asset']].append((s['bars'][0]['from'],s['bars'][-1]['from']))
    counts=Counter();kept=[]
    for s in exclude_overlaps(raw):
        intervals=by_asset[s['asset']]
        bars=[b for b in s['bars'] if not any(lo<=b['from']<=hi for lo,hi in intervals)]
        d=s['archive'];counts[d,'raw']+=s['raw_rows'];counts[d,'candidate_overlap_removed']+=s['excluded_overlap']
        counts[d,'prior_overlap_removed']+=len(s['bars'])-len(bars);counts[d,'retained']+=len(bars)
        if bars:kept.append(dict(s,bars=bars))
    return raw,kept,[dict(directory=k[0],metric=k[1],count=v) for k,v in sorted(counts.items())]


def study(prior,candidates,progress=None):
    raw,kept,counts=prepare(prior,candidates)
    metadata=[dict(source=s['member'],kind='HISTORICAL_M1',manifest_sha256=s['sha256'],records=len(s['bars']),
                   max_timestamp_ns=s['bars'][-1]['end']*10**9) for s in raw]
    return dict(status='HISTORICAL_M1_PROXY_ONLY',authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                raw_source_metadata=metadata,counts=counts,prior_count=len(prior),retained_sources=len(kept),
                result=m1(kept,progress) if kept else None,
                limitations=['No independence claim: old repository data, originally used in research.',
                             'M1 proxy cannot reproduce 30-second or broker execution labels.'])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan',type=Path);args=p.parse_args()
    plan=json.loads(args.plan.read_bytes())
    if plan.get('purpose')!='HISTORICAL_M1_REPOSITORY_STRESS_ONLY':raise ValueError('INVALID_PLAN')
    prior=[];candidates=[]
    for x in plan['previous_archives']:prior.extend(load_archive(args.plan.parent/x['path'],x['sha256']))
    for x in plan['repository_archives']:candidates.extend(load_repository(args.plan.parent/x['path'],x['sha256']))
    print(json.dumps(study(prior,candidates),indent=2,allow_nan=False))

if __name__=='__main__':main()
