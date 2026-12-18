"""One independent check of the regional audit on new public US station IDs.

First save the deterministic sampling plan. Fetch pre-2025 records. Test records
require a separate method lock and a digest match on all analysis files.
"""
from pathlib import Path
import sys,hashlib,json,re
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from field_model import ROOT,OUT,DATA,digest,KEY
from more_rows import parse
import collect as c
RAW=ROOT/'research'/'reserve'
META=ROOT/'research'/'raw'/'51_station.zip'
PLAN=OUT/'reserve_plan.json'
RULES=OUT/'reserve_methods.json'
SITES=DATA/'reserve_stations.csv'
c.CACHE=RAW
PRIOR=['train','additional','archive','transfer','regional_test','regional_pilot','regional_history','james_test','james_past','virginia_test','virginia_past','additional_measurements','transfer_measurements']
SOURCES=['research/reserve_sites.py','research/collect.py','research/more_rows.py','research/transfer.py','research/raw/51_station.zip','regional/protocol.json','regional/local.py','regional/audit.js','results/release.json','results/review.json']
def save(path,data):
    if path.exists() and data!=path.read_text():raise ValueError('Changed artifact '+path.name)
    path.write_text(data)
def verify():
    p=json.loads(PLAN.read_text())
    for filename,sha in p['inputs'].items():assert digest(ROOT/filename)==sha,filename
def reserve():
    used=set()
    for k in PRIOR:used.update(pd.read_csv(DATA/(k+'.csv'),dtype=str,usecols=['site_id']).site_id)
    rows=[]
    for item in c.read(META):
        s=item['Location_Identifier'];b=item['Location_HUCEightDigitCode']
        if s in used or item['Location_Type'] not in ('Stream','River/Stream'):continue
        if not re.fullmatch('[0-9]{8}',b) or b.startswith(('020801','020802')):continue
        key=hashlib.sha256(('Conrad-V8-regional-audit::'+s).encode()).hexdigest()
        rows.append(dict(site_id=s,st='51',provider='STORET',huc8=b,latitude=float(item['Location_Latitude']),longitude=float(item['Location_Longitude']),key=key))
    pop=pd.DataFrame(rows).sort_values(['huc8','key'])
    q=pop.groupby('huc8',sort=False).head(10)
    assert q.site_id.is_unique and set(q.site_id).isdisjoint(used)
    save(SITES,q.to_csv(index=False))
    plan=dict(subject='Additional Virginia CFU-only study for local historical audit. New site IDs from a public program, familiar watersheds. This is a retrospective methods check, not a new country or a hardware trial.',
              source='All remaining STORET stream/river stations in the existing state 51 WQP list with an eight-digit HUC outside 020801 and 020802 after excluding the station IDs in all specified prior analysis datasets. Up to 10 by lowest deterministic SHA256 per basin, independent of levels and number of results. Metadata is conditional on monitors with E. coli data. No population extrapolation.',
              candidates=len(pop),selected=len(q),basins=q.huc8.nunique(),
              dates='Historical Jan 1, 2013 to Dec 17, 2024. Evaluation Jan 1, 2025 to Dec 11, 2026. Retain CFU/100 mL only, one station-day, same-activity measurements preferred to an unambiguous identical-timestamp field record. Exclude qualified, censored and incomplete measurements. Apply V8 instrument range then register rounding. No weather.',
              intention='Use the regional audit as written on stations with three or more earlier CFU records. Compare against historical rate, local season without sensors and V8 using the same eligible CFU histories. Check discrimination, errors and how many elevated results are caught with a fixed number of follow-ups. Report coverage including new sites and any subgroup failures.',
              inputs={f:digest(ROOT/f) for f in SOURCES+['data/'+v+'.csv' for v in PRIOR]+['data/'+SITES.name]})
    save(PLAN,json.dumps(plan,indent=2)+'\n')
    print('Eligible',len(pop),'selected',len(q),'basins',q.huc8.nunique(),'plan',digest(PLAN))
def check_methods():
    verify()
    methods=json.loads(RULES.read_text())
    for f,h in methods['inputs'].items():assert digest(ROOT/f)==h,f
def fetch(stage):
    assert stage in ['past','test']
    verify()
    if stage=='test':check_methods()
    RAW.mkdir(exist_ok=True)
    frame=pd.read_csv(SITES,dtype={'site_id':str,'huc8':str,'st':str})
    sites=frame.set_index('site_id').to_dict(orient='index')
    lo,hi=('2013-01-01','2024-12-17') if stage=='past' else ('2025-01-01','2026-12-11')
    days=dict(startDateLo='01-01-2013',startDateHi='12-17-2024',mimeType='csv',zip='yes') if stage=='past' else c.DATES
    batches=[(f'{stage}_{i:03}',frame.site_id.iloc[i:i+12].tolist()) for i in range(0,len(frame),12)]
    def get(arg):
        name,ids=arg
        return c.fetch(name,'Result',dict(siteid=ids,providers='STORET',characteristicName=c.CHARS,dataProfile='basicPhysChem',**days))
    files=[]
    for chunk in (4,1,0):
        retry=[]
        with ThreadPoolExecutor(max_workers=2) as pool:
            for (name,ids),f in zip(batches,pool.map(get,batches)):
                if f:files.append(f)
                elif chunk:retry.extend((f'{name}_r{i}',ids[i:i+chunk]) for i in range(0,len(ids),chunk))
                else:raise RuntimeError('Missing data for '+name)
        batches=retry
        if not batches:break
    raw=pd.DataFrame(r for f in sorted(files) for r in parse(f,sites,lo,hi))
    assert set(raw.site_id)<=set(sites)
    cfu=raw[raw.ecoli_unit.eq('CFU/100ML')].sort_values(KEY+['match','time','activity'])
    d=cfu.drop_duplicates(KEY).sort_values(['date','site_id'])
    assert d.date.min()>=lo and d.date.max()<=hi
    save(DATA/f'reserve_{stage}.csv',d.to_csv(index=False))
    manifest=dict(eligible_before_unit=raw.drop_duplicates(KEY).shape[0],cfu_station_days=len(d),
     sources={f.name:dict(sha256=digest(f),url=f.with_suffix('.url').read_text().strip()) for f in sorted(files)+[META]})
    save(DATA/f'reserve_{stage}_sources.json',json.dumps(manifest,indent=2)+'\n')
    print(stage,'CFU days',len(d),'stations',d.site_id.nunique(),'basins',d.huc8.nunique(),flush=True)
if __name__=='__main__':
    if 'reserve' in sys.argv:reserve()
    if 'past' in sys.argv:fetch('past')
    if 'test' in sys.argv:fetch('test')
