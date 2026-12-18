// Aggregate retrospective checks only. No deployable model or live alert is returned.
const regionalAudit=(()=>{
'use strict';
const header='site_id,date,water_temp_c,ph,specific_conductance_us_cm,ecoli_per_100ml,ecoli_unit';
const numeric=/^(?:\d+(?:\.\d*)?|\.\d+)$/;
const siteOK=/^[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}$/;
function parseRows(s){
  if(typeof s!=='string'||s.length>6000000)throw Error('Choose a UTF-8 CSV under 6 MB.');
  const lines=s.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n').trimEnd().split('\n');
  if(lines.length<2||lines.length>50001)throw Error('Supply a header and up to 50,000 matched station-days.');
  const split=line=>line.split(',').map(v=>v.trim().replace(/^"([^"]*)"$/,'$1'));
  if(split(lines[0]).join(',')!==header)throw Error('Header mismatch. Download the template and keep its seven column names and order.');
  const ids=new Set(),units=new Set();
  const rows=lines.slice(1).map((line,k)=>{
    const fail=text=>{throw Error('Line '+(k+2)+' · '+text)};
    const cells=split(line);
    if(cells.length!==7)fail('Use exactly seven comma-separated values with no thousands separators.');
    const [site,date]=cells;
    if(!siteOK.test(site))fail('Use a consistent site ID starting with a letter or digit. Omit names and addresses.');
    if(!/^\d{4}-\d\d-\d\d$/.test(date))fail('Use YYYY-MM-DD in local calendar time.');
    const [year,month,day]=date.split('-').map(Number),dt=Date.UTC(year,month-1,day);
    if(year<1901||year>2099||month<1||month>12||day<1||new Date(dt).getUTCDate()!==day)fail('Invalid date.');
    if(ids.has(site+'|'+date))fail('More than one reading at this station on this date. Apply a documented selection rule first.');
    ids.add(site+'|'+date);
    const [t,p,e,b]=cells.slice(2,6).map((v,j)=>{
      if(!numeric.test(v)||!Number.isFinite(+v))fail('Use an exact nonnegative value in '+header.split(',')[2+j]+'. Do not round censored lab results or fill blanks.');
      return +v;
    });
    if(p>14)fail('pH is above 14. Check units.');
    const unit=cells[6].toUpperCase();
    if(!['MPN/100ML','CFU/100ML'].includes(unit))fail('Expected E. coli in MPN/100ML or CFU/100ML.');
    units.add(unit);
    const good=t<=45&&p>=2&&p<=12&&e>=1&&e<2000;
    const a=2*Math.PI*((dt-Date.UTC(year,0,1))/86400000+1)/365.25;
    return {site,date,year,y:Number(b>235),good,x:[Math.sin(a),Math.cos(a),Math.sin(2*a),Math.cos(2*a),t/5,p/.5,Math.log1p(e)/.35]};
  });
  if(units.size!==1)throw Error('Keep measurement methods separate. Use a single count unit and source protocol per file.');
  return rows;
}
const sig=z=>1/(1+Math.exp(-z));
const dot=(a,b)=>{let s=0;for(let i=0;i<a.length;i++)s+=a[i]*b[i];return s};
const zeros=n=>new Float64Array(n);
const matrix=(m,n)=>Array.from({length:m},()=>zeros(n));
function solve(A,b){
  // Cholesky solve for the small positive-definite shared-slope block.
  const n=b.length,L=matrix(n,n);
  for(let i=0;i<n;i++)for(let j=0;j<=i;j++){
    let v=A[i][j];for(let k=0;k<j;k++)v-=L[i][k]*L[j][k];
    if(i===j&&v<=0)throw Error('Insufficient variation to solve this dataset.');
    L[i][j]=i===j?Math.sqrt(v):v/L[j][j];
  }
  const x=zeros(n);
  for(let i=0;i<n;i++){
    let z=b[i];for(let j=0;j<i;j++)z-=L[i][j]*x[j];x[i]=z/L[i][i];
  }
  for(let i=n-1;i>=0;i--){
    let z=x[i];for(let j=i+1;j<n;j++)z-=L[j][i]*x[j];x[i]=z/L[i][i];
  }
  return x;
}
const softplus=z=>Math.max(z,0)+Math.log1p(Math.exp(-Math.abs(z)));
function fit(train,prior,n,k){
  const a=Float64Array.from(prior,v=>Math.log(v/(1-v))),b=zeros(k);
  const value=(alpha,beta)=>{
    let v=1.5*dot(beta,beta);
    for(const r of train){const z=alpha[r.j]+dot(beta,r.x);v+=r.w*(softplus(z)-r.y*z)}
    for(const z of alpha)v+=softplus(z)-.5*z;
    return v;
  };
  for(let step=0;step<60;step++){
    const H=matrix(k,k),D=zeros(n),M=matrix(n,k),g=zeros(n),v=zeros(k);
    for(let j=0;j<n;j++){const p=sig(a[j]);g[j]=.5-p;D[j]=p*(1-p)}
    for(let i=0;i<k;i++){H[i][i]=3;v[i]=-3*b[i]}
    for(const {x,y,j,w} of train){
      const p=sig(a[j]+dot(b,x)),h=w*p*(1-p),e=w*(y-p);
      D[j]+=h;g[j]+=e;
      for(let l=0;l<k;l++){
        v[l]+=x[l]*e;M[j][l]+=h*x[l];
        for(let t=0;t<k;t++)H[l][t]+=h*x[l]*x[t];
      }
    }
    for(let j=0;j<n;j++)for(let l=0;l<k;l++){
      const m=M[j][l]/D[j];v[l]-=m*g[j];for(let t=0;t<k;t++)H[l][t]-=m*M[j][t];
    }
    const db=solve(H,v),da=g.map((z,j)=>(z-dot(db,M[j]))/D[j]);
    if([...da,...db].every(z=>Math.abs(z)<1e-9))return x=>sig(a[x.j]+dot(b,x.x));
    const ref=value(a,b);let stepSize=1;
    const advance=(x,dx)=>x.map((z,i)=>z+stepSize*dx[i]);
    while(value(advance(a,da),advance(b,db))>ref+1e-9&&stepSize>1e-5)stepSize*=.5;
    if(stepSize<=1e-5)break;
    a.set(advance(a,da));b.set(advance(b,db));
  }
  throw Error('This file did not converge. Check measurement ranges and station assignments.');
}
function measure(data,k,cut){
  let tp=0,fp=0,tn=0,fn=0,brier=0;
  for(const row of data){
    const v=row[k];brier+=(v-row.y)**2;
    if(row.y){if(v>=cut)tp++;else fn++}
    else{if(v>=cut)fp++;else tn++}
  }
  const ratio=(a,b)=>b?a/b:null;
  return {tp,fp,tn,fn,recall:ratio(tp,tp+fn),precision:ratio(tp,tp+fp),accuracy:ratio(tp+tn,data.length),brier:brier/data.length,alerts:tp+fp};
}
function annual(rows,year,until){
  const earlier=rows.filter(r=>r.good&&r.year>=year-12&&r.date<=(year-1)+'-12-17');
  const future=rows.filter(r=>r.good&&r.year>=year&&r.year<=until);
  const table=new Map();
  for(const r of earlier){
    if(!table.has(r.site))table.set(r.site,{count:0,hits:0,wt:0,c:zeros(7)});
    const s=table.get(r.site),w=2**((r.year-(year-1))/6);
    s.count++;s.hits+=r.y*w;s.wt+=w;
    for(let i=0;i<7;i++)s.c[i]+=w*r.x[i];
  }
  const prior=[];
  for(const [name,s] of table){
    if(s.count<3){table.delete(name);continue}
    s.j=prior.length;prior.push((.5+s.hits)/(1+s.wt));
    s.c=s.c.map(z=>z/s.wt);
  }
  const convert=r=>{
    const s=table.get(r.site);
    return {site:r.site,date:r.date,j:s.j,y:r.y,x:r.x.map((z,i)=>Math.max(-4,Math.min(4,z-s.c[i]))),w:2**((r.year-(year-1))/6)};
  };
  const train=earlier.filter(r=>table.has(r.site)).map(convert);
  const later=future.filter(r=>table.has(r.site)).map(convert);
  if(!later.length)return [];
  const season=fit(train,prior,table.size,4),combo=fit(train,prior,table.size,7);
  return later.map(r=>({site:r.site,date:r.date,y:r.y,rate:prior[r.j],season:season(r),combo:combo(r)}));
}
function run(text,first,policy='frozen',cut=.5){
  if(!Number.isInteger(first)||first<1902||first>2099)throw Error('Select a valid test year.');
  if(!['frozen','annual'].includes(policy)||![.35,.5].includes(cut))throw Error('Invalid study option.');
  const d=parseRows(text).sort((a,b)=>a.site===b.site?a.date.localeCompare(b.date):(a.site<b.site?-1:1));
  const test=d.filter(r=>r.year>=first);
  if(!test.length)throw Error('No records in or after the test year.');
  if(!d.some(r=>r.year<first))throw Error('Choose a later test year to reserve earlier history.');
  const years=[...new Set(test.map(r=>r.year))];
  if(policy==='annual'&&years.length>20)throw Error('For annual updates, use a test period up to 20 years.');
  const q=policy==='frozen'?annual(d,first,2099):years.flatMap(y=>annual(d,y,y));
  if(!q.length)throw Error('No eligible later visits. A station needs three earlier in-range paired dates within the preceding twelve years.');
  const stats={};
  for(const m of ['rate','season','combo'])stats[m]=measure(q,m,cut);
  const covered=new Set(q.map(r=>r.site));
  return {rows:d.length,scored:q.length,eligible:test.filter(r=>r.good).length,available:test.length,sites:covered.size,
    elevated:test.reduce((v,r)=>v+r.y,0),allSites:new Set(test.map(r=>r.site)).size,stats};
}
return {run,parseRows,header};
})();
if(typeof module!=='undefined')module.exports=regionalAudit;
