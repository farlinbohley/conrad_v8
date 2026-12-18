"""Select real, labelled US examples, including false alarms and misses."""
from pathlib import Path
import json
import pandas as pd
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from field_model import ROOT,DATA,OUT,T,PH,EC,LABEL,RAIN,table,KEY
from field_release import cutoff
from pack import BOARD,cpp_table
def run():
    d=table(DATA/'archive.csv').merge(pd.read_csv(OUT/'archive_predictions.csv')[KEY+['matched','in_range','station_wet']],on=KEY)
    d=d[d.matched&d.in_range&d.station_wet.notna()].copy()
    c=cutoff('station_wet')
    r=json.loads((OUT/'review.json').read_text())['review']['station_wet']
    ids=[]
    for day in ['2025-05-20','2025-04-08','2025-07-23','2025-02-03']:
        ids.append(d[(d.site_id=='USGS-06893830')&d.date.eq(day)].index[0])
    for low,high in [(r,c),(0,r),(c,1)]:
        for label in [1,0]:
            select=d[(d.station_wet>=low)&(d.station_wet<high)&d.high.eq(label)&~d.site_id.isin(d.loc[ids,'site_id'])]
            ids.append(select.index[0])
    out=[]
    for i in ids:
        z=d.loc[i]
        t=[*map(int,z.date.split('-')),*map(int,z.time.split(':'))]
        out.append([t,[float(z[k]) for k in [T,PH,EC]],[int(z.date.replace('-','')),[float(z[k]) for k in RAIN]],z.site_id[5:],float(z[LABEL]),z.ecoli_unit.split('/')[0].upper(),float(z.station_wet)])
    (BOARD/'Replay.h').write_text('#pragma once\n#include "Model.h"\nnamespace field {\nstruct Example {Stamp t; Water w; Rain rain; const char* code; double lab; const char* unit; double expected;};\nstatic const Example examples[]={\n'+',\n'.join(map(cpp_table,out))+'};\nconstexpr int exampleCount=sizeof(examples)/sizeof(examples[0]);\n}\n')
    print('Replays',len(out))
if __name__=='__main__':run()
