"""Exploratory sensitivity to a separate follow-up budget within each held-out watershed or Lao site."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from field_model import OUT
from capacity import share
def run():
    d=pd.read_csv(OUT/'agency_predictions.csv',dtype={'basin':str})
    rows=[]
    for (policy,agency),q in d.groupby(['policy','agency']):
        for method in ['rate','season','combo','us','coords','profile']:
            if q[method].isna().any():continue
            by=[share(t.high,t[method],3) for _,t in q.groupby('basin')]
            caught=sum(t[0] for t in by)
            slots=sum(t[1] for t in by)
            rows.append(dict(policy=policy,agency=agency,method=method,visits=len(q),events=int(q.high.sum()),
                groups=len(by),groups_without_slots=sum(not t[1] for t in by),slots=slots,caught=caught,
                missed=q.high.sum()-caught,false_alerts=slots-caught))
    result=pd.DataFrame(rows)
    result.to_csv(OUT/'agency_within.csv',index=False)
    print(result[result.method.isin(['season','combo'])].pivot(index=['policy','agency','slots'],columns='method',values='caught').round(2).to_string())
if __name__=='__main__':run()
