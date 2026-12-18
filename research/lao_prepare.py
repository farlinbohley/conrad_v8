"""Ribolzi et al. DataSuds, CC BY 4.0. See SOURCES.md for full attribution."""
import pandas as pd
from datetime import datetime
import json
from pathlib import Path
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from sklearn.metrics.pairwise import haversine_distances
import subprocess
import sys
from prepare import DATA,digest,KEY,GEO,INPUT,INVENTORY,meteo,RAIN,CACHE
from gauges import BASE
FOLDER=Path(__file__).resolve().parent/'lao'
SERIES={'1YZQHH':(9229,8847,'north','3.2'),'EWOYNK':(9230,8850,'outlet','4.2'),'ZRSBM4':(8852,8851,'campaign','1.2')}

def load():
    frames=[];refs={}
    for key,(i,j,tag,version) in SERIES.items():
        for num in (i,j):
            p=FOLDER/(str(num)+'.tab')
            refs[p.name]=dict(sha256=digest(p),url='https://dataverse.ird.fr/api/access/datafile/'+str(num),doi='10.23708/'+key,version=version,
                           credit='Ribolzi et al., DataSuds, IRD, CC BY 4.0')
        a=pd.read_csv(FOLDER/(str(i)+'.tab'),sep='\t',encoding='latin1')
        a=a.rename(columns={'LAT':'latitude','LONG':'longitude','Date':'date','Time':'time','T':INPUT[0],'pH':INPUT[1],
                       'EC':INPUT[2],'E-coli_4dilutions':'ecoli_per_100ml','Turbidity':'ntu'})
        a['date']=pd.to_datetime(a.date,format='%m/%d/%Y').dt.strftime('%Y-%m-%d')
        def clock(t):
            if pd.isna(t):return np.nan
            return datetime.strptime(t,('%I:%M:%S %p' if 'M' in t else ('%H:%M:%S' if t.count(':')==2 else '%H:%M'))).strftime('%H:%M:%S')
        a['time']=a.time.map(clock)
        a['site_id']='LA-'+a.Outlet
        a['series']=tag
        a['file']=str(i)+'.tab'
        a['line']=np.arange(len(a))+2
        a['ecoli_unit']='MPN/100ML'
        a['year']=a.date.str[:4].astype(int)
        a=a[a[INPUT+['ecoli_per_100ml','time']+GEO].notna().all(axis=1)]
        a=a[a[INPUT[0]].between(0,45)&a[INPUT[1]].between(2,12)&a[INPUT[2]].ge(1)&a[INPUT[2]].lt(2000)&a.ecoli_per_100ml.ge(0)]
        frames.append(a[KEY+['time','year','series','file','line']+GEO+INPUT+['ntu','ecoli_per_100ml','ecoli_unit']])
    t=pd.concat(frames,ignore_index=True)
    # Repeated storm observations do not get extra weight. Give the longer-term series priority.
    t['order']=t.series.eq('campaign').astype(int)
    t=t.sort_values(KEY+['order','time','line']).drop_duplicates(KEY).drop(columns='order')
    t=t.sort_values(['date','site_id']).reset_index(drop=True)
    (DATA/'lao_sources.json').write_text(json.dumps(refs,indent=2)+'\n')
    assert not t.duplicated(KEY).any()
    print(t.groupby('series').agg(n=('site_id','size'),sites=('site_id','nunique'),first=('date','min'),last=('date','max')),flush=True)
    return t


def get(s):
    dest=CACHE/(s+'.dly')
    if dest.is_file():return
    tmp=dest.with_suffix('.part')
    rc=subprocess.run(['curl','-fsSL','--max-time','50','--max-filesize','15000000',BASE+dest.name,'-o',tmp]).returncode
    if not rc and tmp.open('rb').read(11)==s.encode():tmp.replace(dest)
    else:print('Unavailable',s,flush=True)


def run():
    t=load()
    with INVENTORY.open() as f:
        sites=[l.split() for l in f if ' PRCP ' in l and int(l.split()[-2])<=2016 and int(l.split()[-1])>=2016 and
            10<float(l.split()[1])<25 and 96<float(l.split()[2])<110]
    inv=pd.DataFrame(sites,columns=['id',*GEO,'element','first','last']).sort_values('id').reset_index(drop=True)
    km=6371*haversine_distances(np.radians(t[GEO].drop_duplicates()),np.radians(inv[GEO].astype(float)))
    g=inv[km.min(axis=0)<=50].copy()
    print('Nearby GHCN stations',len(g),flush=True)
    if 'preview' in sys.argv:return
    if 'download' in sys.argv:
        with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(get,g.id))
    local={p.stem:p for p in CACHE.glob('*.dly')}
    g=g[g.id.isin(local)].reset_index(drop=True)
    g['url']=BASE+g.id+'.dly';g['sha256']=[digest(local[s]) for s in g.id]
    g.to_csv(DATA/'lao_gauges.csv',index=False)
    # Campaign coordinates can differ slightly between visits, use the recorded coordinates of each observation.
    u=t.copy();u['site_id']=u['site_id']+'@'+u.latitude.astype(str)+'|'+u.longitude.astype(str)
    a=meteo(u,g,local,DATA/'lao_prcp.dly.gz')
    a['site_id']=t.site_id
    print('Full prior week',a[RAIN[-1]].notna().sum())
    a.to_csv(DATA/'lao.csv',index=False,float_format='%.16g')

if __name__=='__main__':run()
