"""Preregistered inclusion by station, matching quality and unit; do not print labels here."""
import json
import math
from collections import defaultdict
from statistics import median
from datetime import datetime
import pandas as pd
from collect import CACHE, ROOT, OLD, CHARS, read, sha, old_ids, batches
from prepare import INPUT, DATA

NAMES=['ecoli_per_100ml']+INPUT[:1]+[INPUT[2],INPUT[1]]
UNITS=[{'mpn/100ml','cfu/100ml'}, {'degc','degf'}, {'us/cm','umho/cm','us/cm@25c','ms/cm'},
       {'stdunits','standardunits','su','phunits','none',''}]
BOUNDS=[(0,1e6),(-2,45),(1,100000),(2,12)]


def build():
    manifest=json.loads((DATA/'transfer_sources.json').read_text())['files']
    old=old_ids()
    grouped=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    metadata={}
    for key,agency,sites in batches():
        f=CACHE/(key+'.zip')
        if not f.exists(): continue
        assert sha(f)==manifest[f.name]['sha256']
        state=key[:2]
        stations=(CACHE/(state+'_station.zip') if agency=='STORET'
                  else OLD/'blind/cache'/(state+'_new_audit_station.zip'))
        for s in read(stations):
            sid=s['Location_Identifier']
            huc=s['Location_HUCEightDigitCode']
            if sid not in sites or sid in old['site_id'] or huc in old['huc8']: continue
            if s['Location_Type'] not in ('Stream','River/Stream') or not (len(huc)==8 and huc.isdigit()): continue
            lat,lon=map(float,(s['Location_Latitude'],s['Location_Longitude']))
            if not (-130<=lon<=-60 and 20<=lat<=55): continue
            metadata[sid]=dict(huc8=huc,state_fips=state,latitude=lat,longitude=lon,
                               source_group=agency,source=f.name,org=s['Org_Identifier'])
        for r in read(f):
            sid=r['Location_Identifier']
            if sid not in metadata or sid not in sites: continue
            act=r['Activity_ActivityIdentifier']
            day=r['Activity_StartDate']
            t=r['Activity_StartTime']
            z=r['Activity_StartTimeZone']
            kind=r['Activity_TypeCode']
            if not act or act in old['activity'] or not t or not z: continue
            if not ('2025-01-01'<=day<='2026-12-11'): continue
            if r['Activity_Media']!='Water' or r['Activity_MediaSubdivision'].lower() not in ('surface water',''):continue
            if r['Result_MeasureStatusIdentifier'] not in ('Accepted','Final','Validated'):continue
            if r['Result_MeasureType']!='Actual' or r['Result_ResultDetectionCondition'] or r['Result_MeasureQualifierCode']:continue
            if kind not in ('Sample-Routine','Field Msr/Obs'):continue
            if r['Result_Characteristic'] not in CHARS:continue
            i=CHARS.index(r['Result_Characteristic'])
            if i==0 and kind!='Sample-Routine': continue
            unit=r['Result_MeasureUnit'].lower().replace(' ','')
            if unit not in UNITS[i]: continue
            try:
                value=float(r['Result_Measure'])
                stamp=datetime.strptime(t+(':00' if len(t)==5 else ''),'%H:%M:%S').strftime('%H:%M:%S')
            except ValueError: continue
            if unit=='degf':value=(value-32)*5/9
            if unit=='ms/cm':value*=1000
            lo,hi=BOUNDS[i]
            if not math.isfinite(value) or not lo<=value<=hi:continue
            grouped[sid,day,stamp,z][act,kind][i].append((value,unit))
    eligible=[]
    for (sid,day,t,z),activities in grouped.items():
        for (act,kind),measures in activities.items():
            if 0 not in measures:continue
            if len(set(u for v,u in measures[0]))!=1:continue
            # Preserve an exact within-activity test and a separately tagged same-timestamp test.
            fields=[(name,v) for (name,k),v in activities.items() if k=='Field Msr/Obs' and set([1,2,3])<=set(v)]
            if all(i in measures for i in [1,2,3]):
                match='activity'; meter_id,m=act,measures
            elif len(fields)==1 and metadata[sid]['source_group']=='STORET':
                match='timestamp'; meter_id,m=fields[0]
            else: continue
            row=dict(site_id=sid,date=day,time=t,zone=z,activity=act,meter_activity=meter_id,
                     match=match,ecoli_unit=measures[0][0][1].upper(),**metadata[sid])
            for i,name in enumerate(NAMES):
                row[name]=median(v for v,u in (measures if i==0 else m)[i])
            eligible.append(row)
    t=pd.DataFrame(eligible).sort_values(['site_id','date','match','time','activity'])
    t=t.drop_duplicates(['site_id','date']).reset_index(drop=True)
    for c in ['site_id','huc8','activity']: assert set(t[c]).isdisjoint(old[c])
    assert not t.duplicated(['site_id','activity']).any()
    print(t.groupby(['match','source_group','state_fips']).agg(n=('date','size'),sites=('site_id','nunique'),basins=('huc8','nunique')))
    print('Total',len(t),'sites',t.site_id.nunique(),'basins',t.huc8.nunique())
    t.to_csv(DATA/'transfer_measurements.csv',index=False)


if __name__=='__main__': build()
