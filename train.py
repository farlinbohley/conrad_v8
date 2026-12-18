"""Model selection with no access to the archive or transfer evaluation files."""
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
import argparse
import json
import numpy as np
import pandas as pd

from field_model import (ROOT,DATA,OUT,KEY,METER,PROFILES,RECIPES,KINDS,CHECKS,fields,training,
                         readable,matrix,fit,predict,folds,digest,counts)

FITS=OUT/'models'
CV=OUT/'development'
for folder in [FITS,CV]: folder.mkdir(parents=True,exist_ok=True)
MODES=[f'{profile}_{condition}' for profile in PROFILES for condition in ['wet','dry']]


def develop(mode, d, pool):
    # Compare variants on exactly the same records within each weather condition.
    d=d[readable(d,mode.endswith('_wet'))].reset_index(drop=True)
    x=matrix(d)[fields(mode)]
    all_rows=[]
    for panel,year,k,tr,va in folds(d):
        a,b=x.loc[tr],x.loc[va]
        hist=d.loc[tr]
        res=d.loc[va,KEY+['huc8','state_fips','high','year','source_group']].copy()
        res['panel'],res['fold']=panel,k
        def candidate(pair):
            recipe,kind=pair
            model=fit(a,hist,recipe,kind)
            return {f'{recipe}:{kind}:{n}':predict(model,b,kind,n)
                    for n in sorted(set(CHECKS+(RECIPES[recipe][2],)))}
        for pred in pool.map(candidate,[(name,kind) for name in RECIPES for kind in KINDS]):
            for name,values in pred.items(): res[name]=values
        all_rows.append(res)
    results=pd.concat(all_rows,ignore_index=True)
    results.to_csv(CV/(mode+'.csv.gz'),index=False,compression={'method':'gzip','mtime':0})
    return results


def skill(y,mat,groups):
    """AUC, accuracy at three sensitivities, and ability to rank within each HUC."""
    def auc(z,values):
        order=np.argsort(-values,axis=0,kind='stable')
        positives=z[order]
        hits=positives.cumsum(axis=0)
        n=z.sum(); size=len(z)
        fp=(1-positives).cumsum(axis=0)
        area=1.-(fp*positives).sum(axis=0)/(n*(size-n))
        central=0
        for sensitivity in (.75,.80,.85):
            m=int(np.ceil(sensitivity*n))
            rank=np.argmax(hits>=m,axis=0)+1
            central+=(size-n+2*m-rank)/size
        return area,central/3
    global_auc,quality=auc(y,mat)
    aucs=[]
    for ix in groups:
        if y[ix].sum()>=4 and (1-y[ix]).sum()>=4:
            aucs.append(auc(y[ix],mat[ix])[0])
    return .40*global_auc+.40*quality+.20*np.mean(aucs,axis=0)


def select(cv):
    parts=[cv[cv.panel.eq(panel)].sort_values(KEY).reset_index(drop=True) for panel in ['basin','time']]
    assert parts[0][KEY+['high']].equals(parts[1][KEY+['high']])
    y=parts[0].high.to_numpy()
    groups=list(parts[0].groupby('huc8').indices.values())
    names=[c for c in cv if ':' in c]
    mat=[v[names].to_numpy() for v in parts]
    sums=[np.zeros((len(y),1)) for _ in mat]
    chosen=[]
    # Limit the device to three distinct members and favor simpler fits on near ties.
    for turn in range(8):
        vals=[skill(y,(s+z)/(turn+1),groups) for s,z in zip(sums,mat)]
        objective=.7*vals[0]+.3*vals[1]
        for i,name in enumerate(names):
            family,kind,n=name.split(':')
            if i not in chosen:
                objective[i]-=.00035*int(n)/240*2**(RECIPES[family][0]-4)
                if len(set(chosen))>=3: objective[i]=-np.inf
        pick=int(np.argmax(objective))
        chosen.append(pick)
        for total,z in zip(sums,mat): total[:,0]+=z[:,pick]
    weights={names[i]:chosen.count(i)/len(chosen) for i in sorted(set(chosen))}
    scores=[s[:,0]/len(chosen) for s in sums]
    cut=threshold(y,scores)
    result=[]
    for d,p in zip(parts,scores):
        for year,ix in [('all',np.ones(len(d),bool))]+[(str(a),d.year.eq(a).to_numpy()) for a in sorted(d.year.unique())]:
            result.append(dict(panel=d.panel.iat[0],period=year,**counts(y[ix],p[ix],cut)))
    return dict(weights=weights,cutoff=cut),result


def threshold(y,scores):
    # Maximize mean accuracy across two designs near 81% recall, with a hard
    # lower bound of 80% on each development panel before rounding.
    grid=np.arange(10,801)*.001
    accs=[]; recalls=[]
    for p in scores:
        tp=y.sum()-np.searchsorted(np.sort(p[y==1]),grid)
        tn=np.searchsorted(np.sort(p[y==0]),grid)
        accs.append((tp+tn)/len(y))
        recalls.append(tp/y.sum())
    worst=np.min(recalls,axis=0)
    value=.7*accs[0]+.3*accs[1]-.10*np.abs(worst-.81)
    smoothed=np.convolve(value,np.ones(11)/11,'same')
    smoothed[worst<.8]=-np.inf
    assert np.isfinite(smoothed).any()
    return round(float(grid[smoothed.argmax()]),3)


def final_fit(mode,spec,d):
    d=d[readable(d,mode.endswith('_wet'))].reset_index(drop=True)
    x=matrix(d)[fields(mode)]
    spec['n_train']=len(d)
    spec['inputs']=fields(mode)
    hashes={}
    for key in spec['weights']:
        recipe,kind,n=key.split(':')
        model=fit(x,d,recipe,kind,int(n))
        dest=FITS/f"{mode}-{key.replace(':','-')}.ubj"
        model.save_model(dest)
        hashes[str(dest.relative_to(ROOT))]=digest(dest)
    return hashes


def run(reuse=False):
    start=perf_counter()
    d=training()
    summaries=[]
    lock=dict(through=d.date.max(),all_historical=len(d),models={},hashes={})
    for path in [ROOT/'field_model.py',ROOT/'train.py',DATA/'train.csv']:
        lock['hashes'][str(path.relative_to(ROOT))]=digest(path)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode in MODES:
            path=CV/(mode+'.csv.gz')
            if not (reuse and path.exists()): develop(mode,d,pool)
            cv=pd.read_csv(path,dtype={'huc8':str})
            spec,result=select(cv)
            lock['hashes'].update(final_fit(mode,spec,d))
            lock['models'][mode]=spec
            summaries.extend(dict(mode=mode,cutoff=spec['cutoff'],**r) for r in result)
            print(mode,round(perf_counter()-start,1),spec['weights'],spec['cutoff'],
                  [(r['panel'],round(r['accuracy'],3),round(r['recall'],3),round(r['auc'],3)) for r in result if r['period']=='all'],flush=True)
            pd.DataFrame(summaries).to_csv(OUT/'validation.csv',index=False)
    lock['hashes']['results/validation.csv']=digest(OUT/'validation.csv')
    (OUT/'lock.json').write_text(json.dumps(lock,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--reuse',action='store_true',help='Only if training code and historical inputs are unchanged')
    run(parser.parse_args().reuse)
