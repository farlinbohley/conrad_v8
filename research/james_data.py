"""Target-market follow-up. Reserve new station IDs, not new watersheds. WQP public files."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from field_model import ROOT,OUT,DATA,KEY,GEO,digest,table
from field_release import LOCK,check
from compact import SPEC,get_config
from more_rows import parse
from gauges import attach
import collect as c

META=c.CACHE/'51_station.zip'
DIR=Path(__file__).resolve().parent/'james'
DIR.mkdir(exist_ok=True)
c.CACHE=DIR
PLAN=OUT/'james_plan.json'
CANDIDATES=DATA/'james_candidates.csv'
PAST=['train','additional','archive','transfer','regional_test','regional_pilot','regional_history']

def reserve():
    check();get_config()
    excluded=set(pd.concat([table(DATA/(k+'.csv'))[['site_id']] for k in PAST],ignore_index=True).site_id)
    rows=[]
    for v in c.read(META):
        sid=v['Location_Identifier'];b=v['Location_HUCEightDigitCode']
        if sid in excluded or len(b)!=8 or not b.startswith('020802') or not b.isdigit():continue
        if v['Location_Type'] not in ['Stream','River/Stream']:continue
        rows.append(dict(site_id=sid,st='51',huc8=b,latitude=float(v['Location_Latitude']),longitude=float(v['Location_Longitude']),provider='STORET'))
    d=pd.DataFrame(rows).sort_values('site_id').reset_index(drop=True)
    assert len(d)==165 and d.huc8.eq('02080204').sum()==11 and d.site_id.is_unique
    d.to_csv(CANDIDATES,index=False)
    plan=dict(market='Virginia James basin, with specific breakout for Rivanna 02080204',
              scope='New public reporting stations in familiar watersheds. Not a test of a named volunteer program or a geographically independent evaluation.',
              rule='All Virginia WQP STORET stream sites listed for E. coli in 2025 through 11 Dec 2026 within 020802 excluding station IDs in prior extracts. Apply the original same-activity or same-time strict quality filters and first paired daily match. Fixed profiles using 2013 through Dec 17 2024. No selection on lab results.',
              main='Combo in range with simulated register precision, no prior rainfall. V8.0 station then map fallback. Report flags and review separately. Check against historical station rate and match three cheaper probes on eligible profiled visits. Shared T, pH, EC inputs to define the matched cohort. Do not use these visits to refit.',
              secondary='Rain where available, basin coverage, smaller probes with and without profile, context-only comparator. Evaluate extra model results retrospectively on earlier US groups separately.',
              sha256={str(f.relative_to(ROOT)):digest(f) for f in [SPEC,LOCK,META,OUT/'review.json',CANDIDATES,Path(__file__),ROOT/'research/more_rows.py',ROOT/'research/transfer.py',ROOT/'research/field_check.py']})
    text=json.dumps(plan,indent=2)+'\n'
    if PLAN.exists() and PLAN.read_text()!=text:raise RuntimeError('Target plan is frozen')
    PLAN.write_text(text);print('Sites',len(d),'plan',digest(PLAN))

def verify():
    check();get_config()
    for p,h in json.loads(PLAN.read_text())['sha256'].items():assert digest(ROOT/p)==h,p

def load(kind):
    verify();assert kind in ('past','later')
    sites=pd.read_csv(CANDIDATES,dtype={'site_id':str,'huc8':str,'st':str})
    data=sites.set_index('site_id').to_dict(orient='index')
    past=kind=='past'
    if not past:assert (DATA/'james_past.csv').exists()
    first,end=('2013-01-01','2024-12-17') if past else ('2025-01-01','2026-12-11')
    dates=dict(startDateLo='01-01-2013',startDateHi='12-17-2024',mimeType='csv',zip='yes') if past else c.DATES
    def request(tasks):
        key,items=tasks
        return c.fetch(key,'Result',dict(siteid=items,providers='STORET',characteristicName=c.CHARS,dataProfile='basicPhysChem',**dates))
    todo=[(kind+'_%03d'%n,sites.site_id.iloc[n:n+12].tolist()) for n in range(0,len(sites),12)]
    files=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for sz in [4,1,0]:
            fail=[]
            for (key,items),p in zip(todo,pool.map(request,todo)):
                if p:files.append(p)
                elif sz:fail.extend((key+'_r'+str(i),items[i:i+sz]) for i in range(0,len(items),sz))
                else:raise RuntimeError('Incomplete station data: '+key)
            todo=fail
            if not todo:break
    rows=[r for f in sorted(files) for r in parse(f,data,first,end)]
    d=pd.DataFrame(rows).sort_values(KEY+['match','time','activity']).drop_duplicates(KEY).sort_values(['date','site_id']).reset_index(drop=True)
    assert not d.duplicated(KEY).any() and d.site_id.isin(data).all()
    d.to_csv(DATA/('james_'+kind+'.csv'),index=False)
    sources={f.name:dict(sha256=digest(f),url=f.with_suffix('.url').read_text().strip()) for f in files+[META]}
    (DATA/('james_'+kind+'_sources.json')).write_text(json.dumps(sources,indent=2)+'\n')
    print(kind,len(d),'paired rows at',d.site_id.nunique(),'sites')
    if not past:
        w=attach(d[KEY+GEO],'james',n=2,download=True)
        d.merge(w,on=KEY+GEO,validate='1:1').to_csv(DATA/'james_test.csv',index=False,float_format='%.16g')

if __name__=='__main__':
    if 'reserve' in sys.argv:reserve()
    if 'past' in sys.argv:load('past')
    if 'later' in sys.argv:load('later')
