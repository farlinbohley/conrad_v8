"""Additional 2012-23 activities. Match like the separate transfer cohort without sharing basins."""
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import median
from datetime import datetime
from collections import defaultdict
from math import isfinite
import pandas as pd
from collect import read, sha, CHARS
from prepare import DATA, FIELDS, KEEP, KEY, INPUT, table
from transfer import BOUNDS, UNITS, NAMES

SOURCE=Path(__file__).resolve().parent/'additional'


def parse(f,stations,first='2012-01-01',through='2023-12-31'):
    groups=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    for r in read(f):
        s=r['Location_Identifier']
        act=r['Activity_ActivityIdentifier']
        day=r['Activity_StartDate']
        tm=r['Activity_StartTime']
        zone=r['Activity_StartTimeZone']
        kind=r['Activity_TypeCode']
        if s not in stations or not act or not tm or not zone or not first<=day<=through: continue
        if r['Activity_Media']!='Water' or r['Activity_MediaSubdivision'].lower() not in ('surface water',''):continue
        if r['Result_MeasureStatusIdentifier'] not in ('Accepted','Final','Validated','Historical'):continue
        if r['Result_MeasureType']!='Actual' or r['Result_ResultDetectionCondition'] or r['Result_MeasureQualifierCode']: continue
        if kind not in ('Sample-Routine','Field Msr/Obs'):continue
        if r['Result_Characteristic'] not in CHARS:continue
        i=CHARS.index(r['Result_Characteristic'])
        if not i and kind!='Sample-Routine':continue
        u=r['Result_MeasureUnit'].lower().replace(' ','')
        if u not in UNITS[i]:continue
        try:
            value=float(r['Result_Measure'])
            t=datetime.strptime(tm+(':00' if len(tm)==5 else ''),'%H:%M:%S').strftime('%H:%M:%S')
        except ValueError:continue
        if u=='degf':value=(value-32)*5/9
        if u=='ms/cm':value*=1000
        lo,hi=BOUNDS[i]
        if not isfinite(value) or not lo<=value<=hi: continue
        groups[s,day,t,zone][act,kind][i].append((value,u))
    rows=[]
    for (s,day,t,zone),activity in groups.items():
        for (act,kind),r in activity.items():
            if 0 not in r or len({u for v,u in r[0]})!=1:continue
            if {1,2,3}<=r.keys():
                match='activity'
                m=r
                sid=act
            else:
                options=[(k,v) for (k,z),v in activity.items() if z=='Field Msr/Obs' and {1,2,3}<=v.keys()]
                if len(options)!=1 or stations[s]['provider']!='STORET':continue
                match='timestamp'
                sid,m=options[0]
            a=stations[s]
            out=dict(site_id=s,huc8=a['huc8'],latitude=a['latitude'],longitude=a['longitude'],
                     state_fips=a['st'],date=day,time=t,zone=zone,activity=act,meter_activity=sid,
                     source_file=f.name,source_group=a['provider']+'_'+match,match=match,
                     ecoli_unit=r[0][0][1].upper())
            for i,k in enumerate(NAMES):
                out[k]=median(value for value,u in (m if i else r)[i])
            rows.append(out)
    return rows


def run():
    candidates=pd.read_csv(DATA/'additional_stations.csv',dtype={'site_id':str,'huc8':str,'st':str})
    stations=candidates.set_index('site_id').to_dict(orient='index')
    ref=table(DATA/'train.csv')
    transfer=pd.read_csv(DATA/'transfer_measurements.csv',dtype=str,usecols=['site_id','huc8'])
    blocked=set(transfer.huc8)
    rows=[]; stats=[]
    for file in sorted(SOURCE.glob('*_0??.zip')):
        batch=parse(file,stations)
        rows.extend(batch)
        stats.append(dict(file=file.name,eligible=len(batch),sha256=sha(file)))
    df=pd.DataFrame(rows)
    df=df.sort_values(KEY+['match','time','activity']).drop_duplicates(KEY)
    df=df[~pd.MultiIndex.from_frame(df[KEY]).isin(pd.MultiIndex.from_frame(ref[KEY]))].copy()
    df=df[~df.activity.isin(ref.activity)].copy()
    assert len(df)>0 and not df.duplicated(KEY).any()
    assert set(df.huc8).isdisjoint(blocked) and set(df.site_id).isdisjoint(transfer.site_id)
    assert df.date.max()<='2023-12-31'
    df.to_csv(DATA/'additional_measurements.csv',index=False)
    pd.DataFrame(stats).to_csv(DATA/'additional_counts.csv',index=False)
    print(df.groupby('source_group').agg(n=('site_id','size'),sites=('site_id','nunique'),basins=('huc8','nunique'),states=('state_fips','nunique')))
    print('total',len(df),'sites',df.site_id.nunique(),'basins',df.huc8.nunique())


if __name__=='__main__':run()
