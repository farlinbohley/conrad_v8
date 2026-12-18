// Start with the exact records, weights and metrics shipped in the browser file.
// Exercise each user-selectable probe with absent channels genuinely missing.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const base=path.resolve(__dirname,'..');
const html=fs.readFileSync(path.join(base,'../Conrad V8.html'),'utf8');
const payload=id=>JSON.parse(html.split('id="'+id+'">')[1].split('</script>')[0]);
assert(html.includes(fs.readFileSync(path.join(base,'prototype/engine.js'),'utf8')));
const packed=payload('weights'),records=payload('visits'),tables=payload('metrics');
const model=require('../prototype/engine.js')(packed);
const names=['archive','transfer','regional_test','james_test'];
const quantum=(v,t)=>typeof v==='number'?Math.sign(v)*Math.floor(Math.abs(v)*t+.5+1e-9)/t:NaN;
const between=(x,a,b)=>Number.isFinite(x)&&x>=a&&x<=b;
const valid=({temp,ph,ec})=>between(temp,0,45)&&between(ph,2,12)&&between(ec,1,2000)&&ec<2000;
assert.equal(records.length,4603);
assert.equal(model.byID.size,911);
assert.equal(model.byCode.size,911);
const counts=new Map(),hash=(...xs)=>xs.join('|');
const store=(k,event,positive,known)=>{
 const row=counts.get(k)||{n:0,positives:0,profiled:0,tp:0,fp:0,fn:0,tn:0};
 row.n++;row.positives+=+event;row.profiled+=+known;
 row[event?positive?'tp':'fn':positive?'fp':'tn']++;counts.set(k,row);
};
let actual=0,checks=0,skips=0,rawScores=0;
const seen=new Set();
for(const r of records){
 const [id,date,t,,,source,temp,ph,ec,rain,lat,lon,lab,,,huc8]=r;
 const key=hash(id,date);assert(!seen.has(key),key);seen.add(key);
 const site=model.byID.get(id),known=!!site,code=site?.[0],time=[...date.split('-'),...t.split(':')].map(Number);
 const z={temp,ph,ec,lat,lon,time,code,rain,place:known?'station':'map',probe:'full'};
 const replay=model.classify(z);
 if(valid(z)){
   assert(Number.isFinite(replay.score),key+' · '+replay.reason);rawScores++;
 }else assert.equal(replay.label,'Readings only');
 const q={...z,temp:quantum(temp,10),ph:quantum(ph,100),ec:quantum(ec,10),lat:quantum(lat,1e5),lon:quantum(lon,1e5)};
 assert.equal(model.classify({...q,place:'none'}).label,'Readings only');
 if(!valid(z)||!valid(q)){skips++;continue}
 const scopes=['all',known?'known':'unknown'];
 if(source===3&&huc8==='02080204')scopes.push('rivanna');
 for(const w of ['dry','wet']){
   if(w==='wet'&&!rain)continue;
   for(const sensor of ['temp','ph','ec','full','map','auto_temp','auto_ph','auto_ec','auto_full']){
     const auto=sensor.startsWith('auto_'),p=sensor.replace('auto_',''),probe=p==='map'?'full':p;
     const place=auto?(known?'station':probe==='full'?'map':'us'):(p==='map'?'map':'us');
     const a={...q,place,probe,rain:w==='wet'?rain:null,code:place==='station'?code:null};
     if(place!=='map')delete a.lat,delete a.lon;
     if(['temp','ph'].includes(probe))delete a.ec;
     if(['temp','ec'].includes(probe))delete a.ph;
     const d=model.classify(a);
     assert(Number.isFinite(d.score),key+' · '+sensor+' · '+d.reason);actual++;
     const expected=place==='station'?(probe==='full'?'station':'s_'+probe):place==='map'?'map':probe;
     assert.equal(d.name,expected+'_'+w);
     if(probe==='full')assert.deepEqual(model.classify({...a,probe:'pair'}),d);
     for(const band of ['standard','review']){
       const positive=band==='standard'?d.label==='Flagged':d.label!=='Below cutoff';
       for(const scope of scopes)store(hash(names[source],scope,w,band,sensor),lab>235,positive,known);
     }
   }
 }
}
function compare(row,key){
 const actual=counts.get(key);
 assert(actual,key);
 for(const label of ['n','tp','fp','tn','fn','positives','profiled']){
    assert.equal(actual[label],Number(row[label]??row.profiled_rows),key+' · '+label);
 }
 for(const [name,val] of Object.entries({accuracy:(actual.tp+actual.tn)/actual.n,precision:actual.tp/(actual.tp+actual.fp),recall:actual.tp/actual.positives})){
    if(Number.isFinite(val))assert(Math.abs(val-Number(row[name]))<1e-10,key+' · '+name);
 }
 checks++;
}
for(const r of tables.sensors){
 if(r.model!=='s_baseline')compare(r,hash(r.cohort,r.scope,r.weather,r.band,r.model));
}
for(const r of tables.offline){
 if(!['all','known','unknown','rivanna'].includes(r.scope))continue;
 compare(r,hash(r.cohort,r.scope,'dry',r.band==='std'?'standard':r.band,'auto_full'));
}
console.log({rawScores,skips,routedScores:actual,verifiedRows:checks});
