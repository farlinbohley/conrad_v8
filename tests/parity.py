"""Parity test on complete and incomplete data, with desktop C++ (same header) and optional JS."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import io
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
import pandas as pd
from field_model import DATA,OUT,ROOT,KEY,METER,T,PH,EC,RAIN,GEO,table,matrix
from field_extension import profiles,MODES,check,score,cutoff,station_x,config,bands as all_bands
from season import join,make,month_profile

HERE=Path(__file__).resolve().parent
HW=ROOT/'hardware'/'ConradField'


def build_cases():
    codes=pd.read_csv(DATA/'firmware_sites.csv',dtype={'code':str}).set_index('site_id').code.to_dict()
    datasets=['archive','transfer','james_test']
    if (DATA/'regional_test.csv').exists():datasets.append('regional_test')
    d=pd.concat([table(DATA/(k+'.csv')) for k in datasets],ignore_index=True)
    # Synthetic calendar edge cases exercise leap-day, month boundaries and near-zero rain.
    q=d[d.site_id.isin(codes)&d[METER+RAIN].notna().all(axis=1)].iloc[:12].copy()
    for k,(i,row) in enumerate(q.iterrows(),start=1):
        q.loc[i,'date']='2028-%02d-%02d'%(k,29 if k==2 else 1)
        q.loc[i,'time']='23:59:59' if k==2 else '00:00:00'
        q.loc[i,RAIN]=[0.,0.,0.,.1]
    d=pd.concat([d,q],ignore_index=True)
    assert d.time.notna().all()
    x=matrix(d);s=station_x(d)
    assert not s.index.duplicated().any()
    expected=np.full((len(d),len(MODES)),np.nan)
    for i,mode in enumerate(MODES):
        use=s if mode.startswith(('station','s_')) else x
        valid=use[config()['models'][mode]['inputs']].notna().all(axis=1)
        if not valid.any():continue
        expected[use.index[valid],i]=score(mode,use[valid])
    cases=[]
    for r in d.to_dict(orient='records'):
        good=all(pd.notna(r[n]) for n in RAIN)
        parts=[*map(int,r['date'].split('-')),*map(int,r['time'].split(':'))]
        cases.append(parts+[r[n] for n in METER]+[int(good)]+[r[n] if good else 0 for n in RAIN]+[r[n] for n in GEO]+[codes.get(r['site_id'],'-')])
    return cases,expected


def verify(label,observed,target):
    assert observed.shape==target.shape,(observed.shape,target.shape)
    assert np.array_equal(np.isnan(observed),np.isnan(target)),str(np.argwhere(np.isnan(observed)!=np.isnan(target))[:5])
    err=np.abs(observed-target)
    thresholds=np.array([cutoff(m) for m in MODES])
    review=all_bands()
    bands=np.array([review[m] for m in MODES])
    mismatch=(observed>=thresholds)!=(target>=thresholds)
    mismatch|=(observed>=bands)!=(target>=bands)
    peak=float(np.nanmax(err));xy=np.unravel_index(np.nanargmax(err),err.shape)
    print(label,'max delta %.3g'%peak,'row',xy[0],MODES[xy[1]],'different decisions',int(mismatch.sum()),flush=True)
    assert peak<2e-6 and mismatch.sum()==0,(xy,observed[xy],target[xy])
    return dict(max_absolute_error=peak,changed_decisions=int(mismatch.sum()))


def run(js=False):
    check()
    cases,expected=build_cases()
    encoded='\n'.join(' '.join(str(x) for x in row) for row in cases)+'\n'
    result=dict(rows=len(cases),synthetic=12,valid_comparisons=int(np.isfinite(expected).sum()),
                profiles={m:int(np.isfinite(expected[:,i]).sum()) for i,m in enumerate(MODES)})
    print('Rows',len(cases),'scorable',result['valid_comparisons'],flush=True)
    with TemporaryDirectory() as tmp:
        binary=Path(tmp)/'check'
        subprocess.run(['c++','-O2','-std=c++17','-I'+str(HW),HERE/'inference.cpp',HW/'Weights.cpp',HW/'Sites.cpp','-o',binary],check=True)
        output=subprocess.run([binary],input=encoded,text=True,capture_output=True,check=True).stdout
        result['cpp']=verify('C++',np.loadtxt(io.StringIO(output)),expected)
    if js:
        output=subprocess.run(['node',HERE/'inference.cjs'],input=encoded,text=True,capture_output=True,check=True).stdout
        result['js']=verify('JS',np.loadtxt(io.StringIO(output)),expected)
    (OUT/'parity.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':run('--js' in sys.argv)
