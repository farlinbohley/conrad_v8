// Aggregate only. Credit tied alternatives equally when a follow-up limit falls inside a tie.
function capacityCheck(records){
  'use strict';
  const labels=['rate','season','combo'],size=records.length;
  function compare(rows,denominator){
    const slots=Math.floor(rows.length/denominator);
    const events=rows.reduce((n,r)=>n+r.y,0);
    const counts={};
    for(const m of labels){
      const sorted=rows.map(r=>r[m]).sort((a,b)=>b-a);
      let above=0,caught=0,tieN=0,tieY=0;
      if(slots)for(const r of rows){
        if(r[m]>sorted[slots-1]){above++;caught+=r.y}
        if(r[m]===sorted[slots-1]){tieN++;tieY+=r.y}
      }
      const credit=caught+(tieN?tieY*(slots-above)/tieN:0);
      counts[m]={caught:credit,missed:events-credit,false:slots-credit,
                 recall:events?credit/events:null,precision:slots?credit/slots:null,ties:tieN};
    }
    return {n:rows.length,slots,events,counts};
  }
  const result={};
  for(const d of [6,3,2])result[d]=compare(records,d);
  const quarters=Array.from({length:4},()=>[]),months=new Map();
  for(const r of records){
    quarters[Math.floor((Number(r.date.slice(5,7))-1)/3)].push(r);
    const m=r.date.slice(0,7);if(!months.has(m))months.set(m,[]);months.get(m).push(r);
  }
  result.quarters=quarters.map(rows=>compare(rows,3));
  const parts=[...months.values()].map(rows=>compare(rows,3));
  const total=k=>parts.reduce((v,p)=>v+p[k],0);
  const counts={};
  for(const m of labels)counts[m]={caught:parts.reduce((v,p)=>v+p.counts[m].caught,0)};
  result.perMonth={n:size,events:total('events'),slots:total('slots'),counts};
  return result;
}
if(typeof module!=='undefined')module.exports=capacityCheck;
