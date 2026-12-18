"""Cache V7 predictions for comparison. Only the original verified local estimator is loaded."""
from pathlib import Path
import sys
import json
import joblib
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent/'conrad_v7'
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(OLD))
from field_model import DATA,KEY,digest,table
HASH='8247004563bd99e165f36b8649ae776bbe81cf224a96d6c6004fc31934acffaf'

def run():
    manifest=json.loads((OLD/'results/locked.json').read_text())
    file=OLD/'results/v7.joblib'
    assert digest(file)==HASH==manifest['sha256']['results/v7.joblib']
    for code in ['ensemble.py','portable.py']:
        if code in manifest['sha256']:assert digest(OLD/code)==manifest['sha256'][code]
    import ensemble as prev
    bundle=joblib.load(file)
    assert bundle['cutoff']==manifest['v7_cut']==.2743
    d=table(DATA/'archive.csv')
    old=pd.concat([pd.read_csv(OLD/'results'/f'{k}_predictions.csv') for k in ('benchmark','geographic','blind')])
    orig=d[KEY+['high']].merge(old[KEY+['above_235','v7','v7_flag']],on=KEY,validate='1:1')
    assert len(orig)==len(d) and orig.above_235.equals(orig.high)
    assert np.array_equal((orig.v7>=.2743).astype(int),orig.v7_flag)
    replay=prev.score(bundle,prev.features(d,DATA/'archive.csv'))
    err=np.max(np.abs(replay-orig.v7))
    print('Recomputed maximum V7 replay delta',err)
    assert np.array_equal(replay>=.2743,orig.v7_flag)
    orig[KEY+['v7']].to_csv(DATA/'v7_archive.csv',index=False)
    transfer=table(DATA/'transfer.csv')
    scores=prev.score(bundle,prev.features(transfer,DATA/'transfer.csv'))
    out=transfer[KEY].copy();out['v7']=scores
    assert np.isfinite(out.v7).all()
    out.to_csv(DATA/'v7_transfer.csv',index=False)
    print('Reference predictions',len(orig),len(out))

if __name__=='__main__':run()
