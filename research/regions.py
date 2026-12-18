"""Region study. Station metadata only for selection, then historical profiles, then future results."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import json
import hashlib
import pandas as pd
import numpy as np
from prepare import DATA,KEY,GEO,table,digest
from more_rows import parse
import collect as c
BASE=c.CACHE
HERE=Path(__file__).resolve().parent/'regions'
HERE.mkdir(exist_ok=True)
c.CACHE=HERE
NEW='05 09 10 11 12 16 21 22 23 25 27 28 30 31 32 33 34 35 38 46 49 50 54 56'.split()
PRIOR=dict(startDateLo='01-01-2013',startDateHi='12-17-2024',mimeType='csv',zip='yes')


def select():
    blocked=pd.concat([table(DATA/(name+'.csv'))[['site_id','huc8']] for name in ['archive','transfer','train','additional']])
    ids=set(blocked.site_id);huc=set(blocked.huc8)
    rows=[]
    for st in sorted(c.STATES+NEW):
        f=(BASE if st in c.STATES else HERE)/(st+'_station.zip')
        if not f.exists():continue
        for r in c.read(f):
            sid=r['Location_Identifier'];basin=r['Location_HUCEightDigitCode']
            if sid in ids or basin in huc or len(basin)!=8 or not basin.isdigit():continue
            if r['Location_Type'] not in ('Stream','River/Stream'):continue
            try:lat,lon=float(r['Location_Latitude']),float(r['Location_Longitude'])
            except ValueError:continue
            if not (-130<=lon<=-60 and 20<=lat<=55):continue
            rank=hashlib.sha256(('regional_public_test_01|'+sid).encode()).hexdigest()
            rows.append(dict(site_id=sid,st=st,huc8=basin,latitude=lat,longitude=lon,rank=rank,provider='STORET'))
    t=pd.DataFrame(rows).drop_duplicates('site_id').sort_values('rank')
    t['row']=t.groupby(['st','huc8']).cumcount()
    t=t.sort_values(['row','rank']).groupby('st').head(40).sort_values(['st','site_id'])
    t.to_csv(DATA/'regional_candidates.csv',index=False)
    print('Candidates',len(t),'across',t.st.nunique(),'FIPS and',t.huc8.nunique(),'new watersheds',flush=True)
    return t


def sections(t,tag):
    for st,g in t.groupby('st'):
        for i in range(0,len(g),12):
            yield tag+'_'+st+'_%03d'%i, g.site_id.iloc[i:i+12].tolist()


def retrieve(args):
    k,sites=args
    return c.fetch(k,'Result',dict(siteid=sites,providers='STORET',characteristicName=c.CHARS,
                        dataProfile='basicPhysChem',**(c.DATES if k.startswith('future') else PRIOR)))


def inputs(which,t,pool):
    jobs=list(sections(t,which))
    failures=[]
    for item,path in zip(jobs,pool.map(retrieve,jobs)):
        if path is None:
            k,sites=item
            failures.extend((k+'_r%d'%i,sites[i:i+4]) for i in range(0,len(sites),4))
    list(pool.map(retrieve,failures))
    stations=t.set_index('site_id').to_dict(orient='index')
    out=[];future=which=='future'
    for f in sorted(HERE.glob(which+'_*.zip')):
        out.extend(parse(f,stations,'2025-01-01' if future else '2013-01-01','2026-12-11' if future else '2024-12-17'))
    a=pd.DataFrame(out).sort_values(KEY+['match','time','activity']).drop_duplicates(KEY)
    assert a.groupby('site_id').huc8.nunique().max()==1
    a.to_csv(DATA/('regional_'+which+'.csv'),index=False)
    print(which,'matched rows',len(a),'sites',a.site_id.nunique(),'basins',a.huc8.nunique(),'states',a.state_fips.nunique(),flush=True)
    return a


def run():
    with ThreadPoolExecutor(max_workers=2) as pool:
        if 'stations' in sys.argv:list(pool.map(c.station,NEW))
        if 'pilot' in sys.argv:
            t=table(DATA/'transfer.csv').drop_duplicates('site_id')[['site_id','state_fips','huc8']+GEO].rename(columns={'state_fips':'st'})
            t['provider']='STORET'
            inputs('pilot',t,pool)
        if 'stations' in sys.argv:select()
        if 'history' in sys.argv or 'future' in sys.argv:
            t=pd.read_csv(DATA/'regional_candidates.csv',dtype={'st':str,'huc8':str})
            # Retrieve history for all selected candidates, independent of labels or match frequency.
            if 'history' in sys.argv:inputs('history',t,pool)
            if 'future' in sys.argv:inputs('future',t,pool)
    meta={p.name:dict(sha256=digest(p),url=p.with_suffix('.url').read_text().strip()) for p in sorted(HERE.glob('*.zip'))}
    failed=[p.stem for p in sorted(HERE.glob('*.url')) if not p.with_suffix('.zip').is_file()]
    (DATA/'regional_sources.json').write_text(json.dumps(dict(files=meta,unavailable=failed),indent=2)+'\n')

if __name__=='__main__':run()
