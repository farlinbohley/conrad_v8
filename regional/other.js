// Inserted inside the audit module at build time. Reuse the audited solver, date parser and weights.
// Earlier records from the test area, including any record from that site, are held out together.
function otherAreas(text,year){
  if(!Number.isInteger(year)||year<1902||year>2099)throw Error('Select a valid first test year.');
  if(text.length>6000000)throw Error('Choose a CSV smaller than 6 MB.');
  const lines=text.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n').trimEnd().split('\n');
  const cells=s=>s.split(',').map(v=>v.trim().replace(/^"([^"]*)"$/,'$1'));
  if(cells(lines[0]).join(',')!==header+',area')throw Error('Use the eight-column template for this check. The final column is area.');
  const areas=new Map(),normal=[header];
  for(let i=1;i<lines.length;i++){
    const fields=cells(lines[i]),id=fields[0],area=fields.pop();
    if(fields.length!==7||!/^[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}$/.test(area))throw Error('Check area on row '+(i+1)+'. Use a short code starting with a letter or digit.');
    if(areas.has(id)&&areas.get(id)!==area)throw Error('Each station belongs to one area. Check row '+(i+1)+'.');
    areas.set(id,area);normal.push(fields.join(','));
  }
  const rows=parseRows(normal.join('\n')).sort((a,b)=>a.site===b.site?a.date.localeCompare(b.date):(a.site<b.site?-1:1));
  const earlier=rows.filter(r=>r.good&&r.year>=year-12&&r.date<=(year-1)+'-12-17');
  const future=rows.filter(r=>r.year>=year),ok=future.filter(r=>r.good);
  if(!earlier.length||!future.length)throw Error('Use both earlier and later eligible records. Check the split year.');
  const target=new Map();
  for(const r of ok){
    const area=areas.get(r.site);
    if(!target.has(area))target.set(area,[]);
    target.get(area).push(r);
  }
  if(target.size*earlier.length>1600000)throw Error('For this browser, reduce the file to one reporting region before testing.');
  const q=[],parts=[];
  for(const [area,visits] of target){
    const train=earlier.filter(r=>areas.get(r.site)!==area);
    if(train.length<30||new Set(train.map(r=>r.site)).size<3||new Set(train.map(r=>areas.get(r.site))).size<2)continue;
    const c=zeros(7);let wt=0,hits=0;
    for(const r of train){
      const w=2**((r.year-(year-1))/6);
      wt+=w;hits+=r.y*w;
      for(let j=0;j<7;j++)c[j]+=w*r.x[j];
    }
    const convert=r=>({x:r.x.map((v,j)=>Math.max(-4,Math.min(4,v-c[j]/wt))),j:0,y:r.y,w:2**((r.year-(year-1))/6)});
    const data=train.map(convert),rate=(.5+hits)/(wt+1);
    const season=fit(data,[rate],1,4),combo=fit(data,[rate],1,7);
    const part=visits.map(r=>{
      const v=convert(r);
      return {site:r.site,date:r.date,y:r.y,rate,season:season(v),combo:combo(v)};
    });
    q.push(...part);parts.push(capacityCheck(part)[3]);
  }
  if(!q.length)throw Error('No area passed. Each test area needs 30 prior visits, three stations and two distinct areas outside it.');
  const total=key=>parts.reduce((n,p)=>n+p[key],0);
  const within={slots:total('slots'),n:total('n'),events:total('events'),counts:{}};
  for(const m of ['rate','season','combo'])within.counts[m]={caught:parts.reduce((n,p)=>n+p.counts[m].caught,0)};
  const common=capacityCheck(q)[3];
  const same=annual(rows,year,2099);
  return {total:future.length,valid:ok.length,scored:q.length,sites:new Set(q.map(r=>r.site)).size,areas:parts.length,
    high:future.reduce((n,r)=>n+r.y,0),common,within,same:same.length?capacityCheck(same)[3]:null};
}
