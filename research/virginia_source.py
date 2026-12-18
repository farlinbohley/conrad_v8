"""One new-station check for methods shortlisted in the James basin. Public WQP results only."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from field_model import ROOT,DATA,OUT,KEY,GEO,RAIN,table,digest
from field_release import LOCK,check
from more_rows import parse
from compact import SPEC
import collect as c
DIR=Path(__file__).resolve().parent/'virginia'
META=c.CACHE/'51_station.zip'
DIR.mkdir(exist_ok=True);c.CACHE=DIR
PLAN=OUT/'virginia_plan.json'
IDS=DATA/'virginia_candidates.csv'
FROZEN=OUT/'adaptation.json'
AGENCIES=['02080103','02080104','02080105','02080106']

def reserve():
    check()
    names=['train','additional','archive','transfer','regional_test','regional_pilot','regional_history',
           'james_test','james_past','additional_measurements','transfer_measurements']
    blocked=set(pd.concat([pd.read_csv(DATA/(k+'.csv'),usecols=['site_id'],dtype=str) for k in names]).site_id)
    rows=[]
    for r in c.read(META):
        sid=r['Location_Identifier'];b=r['Location_HUCEightDigitCode']
        if sid in blocked or b not in AGENCIES or r['Location_Type'] not in ('Stream','River/Stream'):continue
        rows.append(dict(site_id=sid,st='51',huc8=b,latitude=float(r['Location_Latitude']),longitude=float(r['Location_Longitude']),provider='STORET'))
    out=pd.DataFrame(rows).sort_values('site_id').reset_index(drop=True)
    assert len(out)==163 and out.site_id.is_unique
    out.to_csv(IDS,index=False)
    x=dict(title='Additional Virginia transfer check after James-basin analysis. Offline only.',
        target='Every listed new station in Rapidan-Upper Rappahannock, Lower Rappahannock, Mattaponi and Pamunkey HUC8s. Previously seen watersheds but new station IDs. Same Virginia provider. No evidence of international validity.',
        scoring='Historical data from 2013 to 17 Dec 2024 only for station summaries and regional cutoffs. Test 1 Jan 2025 to 11 Dec 2026. V8 quality filters from the James basin, evaluate complete readings in K=1 range rounded to register resolution. No inferences for missing fields. Match all sensor tiers on the same rows.',
        comparisons='Primary unchanged V8.0 three-probe station or map with review vs same model at a single threshold selected for 85% recall separately for profiled and new sites using only prior Virginia James records. Secondary calibrate on earlier local data and compare sensor subsets, false alerts and ranking. Report all outcomes and coverage. No material from this cohort added to the device.',
        files={str(p.relative_to(ROOT)):digest(p) for p in [SPEC,LOCK,META,IDS,Path(__file__),ROOT/'research/more_rows.py',ROOT/'research/transfer.py',DATA/'james_past.csv',ROOT/'research/field_check.py']})
    text=json.dumps(x,indent=2)+'\n'
    if PLAN.exists() and PLAN.read_text()!=text:raise ValueError('Preserve the prior record')
    PLAN.write_text(text)
    print('Reserved',len(out),digest(PLAN))
def verify():
    for f,h in json.loads(PLAN.read_text())['files'].items():assert digest(ROOT/f)==h

def fetch(which):
    verify();assert which in ['past','test']
    if which=='test':
        cfg=json.loads(FROZEN.read_text())
        for f,h in cfg['inputs'].items():assert digest(ROOT/f)==h
    d=pd.read_csv(IDS,dtype={'site_id':str,'st':str,'huc8':str})
    sites=d.set_index('site_id').to_dict(orient='index')
    lo,hi=('2013-01-01','2024-12-17') if which=='past' else ('2025-01-01','2026-12-11')
    dates=dict(startDateLo='01-01-2013',startDateHi='12-17-2024',mimeType='csv',zip='yes') if which=='past' else c.DATES
    def send(j):
        k,ids=j
        return c.fetch(k,'Result',dict(siteid=ids,providers='STORET',characteristicName=c.CHARS,dataProfile='basicPhysChem',**dates))
    pending=[(which+'_%03d'%n,d.site_id.iloc[n:n+12].tolist()) for n in range(0,len(d),12)]
    files=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for s in [4,1,0]:
            again=[]
            for (k,ids),path in zip(pending,pool.map(send,pending)):
                if path:files.append(path)
                elif s:again.extend((k+'_r%d'%n,ids[n:n+s]) for n in range(0,len(ids),s))
                else:raise RuntimeError('Unavailable '+k)
            pending=again
            if not pending:break
    rows=[r for f in sorted(files) for r in parse(f,sites,lo,hi)]
    out=pd.DataFrame(rows).sort_values(KEY+['match','time','activity']).drop_duplicates(KEY).sort_values(['date','site_id']).reset_index(drop=True)
    assert not out.duplicated(KEY).any() and out.site_id.isin(sites).all()
    out.to_csv(DATA/('virginia_'+which+'.csv'),index=False)
    files={p.name:dict(sha256=digest(p),url=p.with_suffix('.url').read_text().strip()) for p in files+[META]}
    (DATA/('virginia_'+which+'_sources.json')).write_text(json.dumps(files,indent=2)+'\n')
    print(len(out),out.site_id.nunique())
if __name__=='__main__':
    if 'reserve' in sys.argv:reserve()
    if 'past' in sys.argv:fetch('past')
    if 'test' in sys.argv:fetch('test')
