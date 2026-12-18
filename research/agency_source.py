"""Four public reporting networks. Freeze site selection before downloading reports.
A separate method check must be recorded before obtaining test reports.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs,urlparse
import hashlib
import json
import sys
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from field_model import ROOT,DATA,OUT,digest,KEY
from more_rows import parse
import collect

STUDY=ROOT/'research'/'agency'
STATIONS=DATA/'agency_candidates.csv'
EXCLUDES=DATA/'agency_previously_queried.csv'
PLAN=OUT/'agency_plan.json'
METHOD=OUT/'agency_methods.json'
NETWORKS={'AZ':('raw/04','AZDEQ_SW'),'FL':('regions/12','21FLGW_WQX'),'IN':('raw/18','INSTOR_WQX'),'MN':('regions/27','MNPCA')}
EARLIER='train additional archive transfer regional_test regional_pilot regional_history james_past james_test virginia_past virginia_test reserve_past reserve_test transfer_measurements additional_measurements regional_future'.split()
collect.CACHE=STUDY

def immutable(path,content):
    if path.exists():
        if content!=path.read_text():raise ValueError(f'Changed reference {path.name}')
        return
    path.write_text(content)

def lock(path,data):
    immutable(path,json.dumps(data,indent=2)+'\n')

def hashes(paths):
    return {p.relative_to(ROOT).as_posix():digest(p) for p in paths}

def check(path):
    for name,h in json.loads(path.read_text())['inputs'].items():
        if digest(ROOT/name)!=h:raise ValueError('Changed input '+name)

def stations():
    if not EXCLUDES.exists():
        # Archive prior site-specific U.S. public request IDs once. Never include any new request.
        requested=set()
        for folder in ['raw','regions','additional','james','virginia','reserve']:
            for link in (ROOT/'research'/folder).glob('*.url'):
                info=parse_qs(urlparse(link.read_text().strip()).query)
                requested.update(info.get('siteid',[]))
        if len(requested)!=2714:raise ValueError('Use saved publication snapshot')
        immutable(EXCLUDES,pd.DataFrame({'site_id':sorted(requested)}).to_csv(index=False))
    seen=set(pd.read_csv(EXCLUDES,dtype=str).site_id)
    files=[DATA/(name+'.csv') for name in EARLIER]
    for f in files:seen.update(pd.read_csv(f,usecols=['site_id'],dtype=str).site_id)
    sources=[Path(__file__),EXCLUDES,ROOT/'research/collect.py',ROOT/'research/more_rows.py',ROOT/'research/transfer.py',*files]
    chosen=[];overview={}
    for agency,(name,provider) in NETWORKS.items():
        path=ROOT/'research'/(name+'_station.zip')
        sources.append(path)
        sites=[]
        for row in collect.read(path):
            s=row['Location_Identifier'];b=row['Location_HUCEightDigitCode']
            if s in seen or not s.startswith(provider+'-') or row['Location_Type'] not in ['Stream','River/Stream']:continue
            if len(b)!=8 or not b.isdigit():continue
            key=hashlib.sha256(('Conrad-Across-Regions-2026::'+s).encode()).hexdigest()
            sites.append(dict(agency=agency,site_id=s,st=name[-2:],huc8=b,provider='STORET',key=key,
                latitude=float(row['Location_Latitude']),longitude=float(row['Location_Longitude'])))
        population=pd.DataFrame(sites).sort_values('key')
        population['rank']=population.groupby('huc8').cumcount()
        selection=population.sort_values(['rank','key']).head(96)
        assert len(selection)==96 and selection.site_id.is_unique
        overview[agency]=dict(network=provider,eligible=len(population),selected=len(selection),basins=selection.huc8.nunique())
        chosen.append(selection)
    frame=pd.concat(chosen,ignore_index=True)
    assert frame.site_id.is_unique and set(frame.site_id).isdisjoint(seen)
    immutable(STATIONS,frame.to_csv(index=False))
    lock(PLAN,dict(title='Regional generalization study on additional U.S. stations. Retrospective public records only.',
        sampling='Previously unused station identifiers. Four agencies with usable MPN reporting in earlier project work, representing different U.S. regions. Use the existing 2025-26 WQP station lists. Exclude earlier site-specific requests and prior study data. Within agency, take one station per HUC8 at a time in deterministic digest order until 96. These are familiar agencies and some familiar basins. Station lists are conditional on having some E. coli data.',
        networks=overview,dates='History 2013-01-01 through 2024-12-17. Later visits 2025-01-01 through 2026-12-11.',
        criteria='Retain MPN/100ML only. Existing exact-activity or exact timestamp parser. One day per site, prefer common activity, then earliest time and activity ID. No weather. Use raw and register-rounded instrument limits. No substitution for missing or censored data. Report eligible visits, agencies and excluded reports.',
        goals='Compare an agency fit with other watersheds only against the same fit without sensors. Also test the existing local method with the station history available. Use a fixed retrospective follow-up workload within agency. Do not change the device.',
        inputs=hashes([*sources,STATIONS])))
    print(overview,'plan',digest(PLAN))

def gather(stage):
    if stage not in ['past','test']:raise ValueError('Use past or test')
    check(PLAN)
    if stage=='test':check(METHOD)
    frame=pd.read_csv(STATIONS,dtype=str)
    lookup=frame.set_index('site_id').to_dict(orient='index')
    start,end,query=('2013-01-01','2024-12-17',dict(startDateLo='01-01-2013',startDateHi='12-17-2024',mimeType='csv',zip='yes')) if stage=='past' else ('2025-01-01','2026-12-11',collect.DATES)
    STUDY.mkdir(exist_ok=True)
    todo=[]
    for agency,d in frame.groupby('agency'):
        for i in range(0,len(d),12):
            todo.append((stage+'_'+agency+'_'+str(i).zfill(2),d.site_id.iloc[i:i+12].tolist()))
    def fetch(x):
        key,ids=x
        return collect.fetch(key,'Result',dict(siteid=ids,providers='STORET',characteristicName=collect.CHARS,dataProfile='basicPhysChem',**query))
    manifest={};missing=[];rows=[]
    for chunk in (4,1,0):
        if not todo:break
        retry=[]
        with ThreadPoolExecutor(max_workers=2) as pool:
            for (key,ids),f in zip(todo,pool.map(fetch,todo)):
                if f is None:
                    if chunk:retry.extend((f'{key}_r{i}',ids[i:i+chunk]) for i in range(0,len(ids),chunk))
                    else:missing.extend(ids)
                    continue
                manifest[f.name]=dict(sha256=digest(f),url=f.with_suffix('.url').read_text().strip())
                rows.extend(parse(f,lookup,start,end))
        todo=retry
    if missing:raise RuntimeError('Incomplete station batches: '+str(missing[:10]))
    q=pd.DataFrame(rows)
    q['agency']=q.site_id.map(frame.set_index('site_id').agency)
    same=q[q.ecoli_unit=='MPN/100ML'].sort_values(KEY+['match','time','activity']).drop_duplicates(KEY)
    assert not same.duplicated(KEY).any() and not same.duplicated('activity').any()
    counts={k:{'all_measurement_sets':len(q[q.agency==k]),'mpn_days':len(g),'paired_sites':g.site_id.nunique(),'basins':g.huc8.nunique()} for k in NETWORKS for g in [same[same.agency==k]]}
    lock(DATA/('agency_'+stage+'_sources.json'),dict(counts=counts,sources=manifest))
    immutable(DATA/('agency_'+stage+'.csv'),same.to_csv(index=False))
    print(counts)
if __name__=='__main__':
    if sys.argv[1]=='plan':stations()
    else:gather(sys.argv[1])
