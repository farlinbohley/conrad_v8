"""Build stable per-station/day extracts from the original public-project archives."""
from pathlib import Path
from datetime import date
from calendar import monthrange
import hashlib
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import haversine_distances

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT.parent
OLD = PARENT/'conrad_v7'
DATA = ROOT/'data'
DATA.mkdir(exist_ok=True)
KEY = ['site_id','date']
RAIN = [f'rain_{i}d_mm' for i in [1,2,3,7]]
GEO = ['latitude','longitude']
INPUT = ['water_temp_c','ph','specific_conductance_us_cm']
KEEP = KEY + ['activity','time','zone','state_fips','huc8'] + GEO + INPUT + ['ecoli_per_100ml','ecoli_unit']
FIELDS = KEEP + RAIN + ['gauge_id','gauge_km','source_group']
WEATHER = [PARENT/'conrad_v4/weather', PARENT/'conrad_v6/audit_data/weather', OLD/'blind/weather']
INVENTORY = WEATHER[0]/'noaa/ghcnd-inventory.txt'
CACHE = ROOT/'research'/'gauges'


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def table(p):
    return pd.read_csv(p,dtype={'state_fips':str,'huc8':str,'site_id':str,'activity':str})


def meteo(data, gauges, sources, save=None):
    """Find the closest complete week in the nearest 10 gauges within 50km."""
    stations = data.groupby('site_id')[GEO].first().reset_index()
    assert stations[GEO].notna().all().all() and gauges.id.is_unique
    dist = 6371.*haversine_distances(np.radians(stations[GEO]), np.radians(gauges[GEO].astype(float)))
    near = np.argsort(dist,kind='stable')[:,:10]
    base = date(int(data.date.min()[:4])-1,12,1)
    stop = date(int(data.date.max()[:4])+1,1,1)
    start, end = base.year, stop.year
    readings = np.full((len(gauges),(stop-base).days),np.nan,dtype=np.float32)
    lines = []
    for j in np.unique(near):
        path = sources[gauges.id.iat[j]]
        with path.open(encoding='ascii') as f:
            for line in f:
                if line[17:21]!='PRCP' or not start<=int(line[11:15])<end: continue
                year,month=int(line[11:15]),int(line[15:17])
                day = date(year,month,1)
                if day<base: continue
                if save: lines.append(line)
                k0 = (day-base).days
                for d in range(monthrange(year,month)[1]):
                    k = 21+8*d
                    v = int(line[k:k+5])
                    if v>=0 and line[k+6]==' ' and line[k+5] not in ('P','A'):
                        readings[j,k0+d]=v/10.
    if save:
        import gzip
        save.write_bytes(gzip.compress(''.join(lines).encode('ascii'),mtime=0))
    idx = pd.Index(stations.site_id).get_indexer(data.site_id)
    assert idx.min()>=0
    order=near[idx]
    km = dist[idx[:,None],order]
    days=(pd.to_datetime(data.date)-pd.Timestamp(base)).dt.days.to_numpy()[:,None,None] - np.arange(1,8)
    values=readings[order[:,:,None],days]
    ok = np.isfinite(values).all(axis=2) & (km<=50)
    n = np.arange(len(data))
    j = ok.argmax(axis=1)
    vals=values[n,j,:].copy()
    vals[~ok.any(axis=1),:]=np.nan
    out=data.copy()
    out[RAIN] = np.round(np.cumsum(vals,axis=1,dtype=float)[:,[0,1,2,6]],1)
    out['gauge_id'] = np.where(ok.any(axis=1),gauges.id.to_numpy()[order[n,j]],'')
    out['gauge_km'] = np.where(ok.any(axis=1),np.round(km[n,j],2),np.nan)
    return out


def saved_gauges():
    locations=pd.concat([pd.read_csv(d/'gauges.csv') for d in WEATHER]).drop_duplicates('id').sort_values('id')
    src={p.stem:p for d in WEATHER for p in (d/'noaa').glob('*.dly')}
    locations=locations[locations.id.isin(src)].reset_index(drop=True)
    return locations,src


def original(group,src,weather=None):
    d=table(src)[KEEP].copy()
    if weather:
        d=d.merge(table(weather),on=KEY,how='left',validate='1:1')
    else:
        d=meteo(d,*saved_gauges())
    d['source_group']=group
    return d[FIELDS]


def build():
    streams=original('original',OLD/'data/streams.csv',OLD/'data/rain.csv')
    train = streams[streams.date<='2024-12-17']
    assert len(train)==19038
    extra=[original('v6_history',PARENT/'conrad_v6/audit_data/history.csv',OLD/'data/geographic_rain.csv'),
           original('v7_history',OLD/'blind/history.csv')]
    earlier=pd.concat([train]+extra,ignore_index=True)
    future=pd.concat([streams[streams.date>='2025-01-01'],
                      original('regional',OLD/'data/geographic.csv',OLD/'data/geographic_rain.csv'),
                      original('v7_test',OLD/'blind/test.csv',OLD/'blind/weather/rain.csv')],ignore_index=True)
    assert len(earlier)==20030 and len(future)==1681
    assert earlier.date.max()<future.date.min()
    assert set(earlier.activity).isdisjoint(future.activity)
    for label,frame in [('historical',earlier),('archive',future)]:
        assert frame.huc8.str.fullmatch('[0-9]{8}').all()
        assert not frame.duplicated(KEY).any()
        print(label, frame.groupby('source_group').agg(rows=('site_id','size'),sites=('site_id','nunique'),hucs=('huc8','nunique'),rain=('rain_7d_mm','count')))
        frame.to_csv(DATA/(label+'.csv'),index=False,float_format='%.16g')
    turb=table(PARENT/'conrad_v3/data/surface_water_v3.csv')
    t=turb.loc[(turb.turbidity_unit=='FNU') & (turb.is_stream==1),KEY+['activity','turbidity']]
    t.rename(columns={'turbidity':'fnu'}).to_csv(DATA/'optics.csv',index=False)
    print('FNU',len(t))


if __name__=='__main__':
    build()
