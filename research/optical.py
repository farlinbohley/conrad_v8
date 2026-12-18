"""Research-only, matched comparison. FNU only. No NTU conversion or cloudy-water scale."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from concurrent.futures import ThreadPoolExecutor
from field_model import DATA, OUT, KEY, matrix, training, table, readable, fit, predict, counts, fields
from train import develop, select


def run():
    obs=pd.read_csv(DATA/'optics.csv')
    key=KEY+['activity']
    def eligible(d):
        matched=d.merge(obs,on=key,how='inner',validate='1:1')
        return matched[readable(matched) & matched.fnu.notna()].reset_index(drop=True)
    tr=eligible(training())
    test=eligible(table(DATA/'archive.csv'))
    assert test.year.min()>tr.year.max() and test.source_group.eq('original').all()
    a,b=matrix(tr),matrix(test)
    summary=[]
    rows=test[KEY+['huc8','state_fips','high']].copy()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode in ['control_wet','optical_wet','control_dry','optical_dry']:
            spec,_=select(develop(mode,tr,pool))
            scores=0
            for key,w in spec['weights'].items():
                fam,kind,n=key.split(':')
                m=fit(a[fields(mode)],tr,fam,kind,int(n))
                scores+=w*predict(m,b[fields(mode)],kind)
            rows[mode]=scores
            summary.append(dict(experiment=mode,n_train=len(tr),cut=spec['cutoff'],
                                **counts(test.high,scores,spec['cutoff'])))
    rows.to_csv(OUT/'optics_predictions.csv',index=False)
    out=pd.DataFrame(summary)
    out.to_csv(OUT/'optics_summary.csv',index=False)
    print(out.round(4).to_string(index=False))


if __name__=='__main__':run()
