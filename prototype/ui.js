(()=>{
'use strict';
const $=id=>document.getElementById(id);
const put=(id,value)=>$(id).textContent=value;
const toggle=(id,v)=>$(id).hidden=!v;
const get=id=>JSON.parse($(id).textContent);
const pct=k=>(100*Number(k)).toFixed(1)+'%';
const numeric=id=>$(id).valueAsNumber;
const fill=(id,v)=>{$(id).value=v??''};
const num=n=>n.toLocaleString('en-US',{maximumFractionDigits:4});
const model=fieldModel(get('weights')),records=get('visits'),results=get('metrics');
const sites=Array.from(model.byCode.values());
const sets=['V7 archive','New watersheds A','New watersheds B','James · new stations'];
const probeNames=['Temperature','pH + temperature','EC + temperature','Combination','Combination + coordinates','History + clock, no probe'];
const mm=['d1','d2','d3','d7'];
const byStation=raw=>model.byCode.get(raw.trim())||model.byID.get(raw.trim())||model.byID.get(raw.trim().toUpperCase());
let section='replay',list=[],active=0,original='',show=false,viewBefore=null;
const selectOpts=(element,items)=>{
  const f=document.createDocumentFragment();
  for(const [name,value] of items)f.append(new Option(name,String(value)));
  element.replaceChildren(f);
};
function formatSite(site){
  const [code,id,h]=site;
  return id+' · code '+code+' · '+Math.round(Math.expm1(h[2]))+' earlier visits · last year '+(2025-h[9]);
}
function read(){
  const t=[$('date').value,$('time').value].join('T');
  const time=t.match(/^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)(?::(\d\d))?$/);
  const code=byStation($('code').value)?.[0]||'';
  return {time:time?time.slice(1).map(v=>Number(v||0)):null,
    temp:numeric('temp'),ph:numeric('ph'),ec:numeric('ec'),probe:$('probe').value,
    place:$('place').value,code,lat:numeric('lat'),lon:-numeric('west'),
    rain:$('wet').checked?mm.map(numeric):null};
}
function labelText(d){
  if(d.reason)return d.reason;
  if(d.label==='Below cutoff')return 'The score fell below both thresholds. Elevated results can still occur.';
  if(d.label==='Review band')return 'Review under the more sensitive rule. The standard rule would skip this visit.';
  return 'The score crossed the standard follow-up threshold. Only independent testing can confirm the result.';
}
function comparison(current,d){
  toggle('answer',section==='replay'&&list.length>0);
  if(section!=='replay'||!list.length)return;
  const r=records[list[active]];
  const changed=original!==JSON.stringify(current);
  put('tag',changed?'Edited inputs':'Archive');
  toggle('reveal',!changed);toggle('old',false);
  if(changed){put('labText','The recorded result belongs to the original measurements. Restore the visit to compare.');return}
  put('reveal',show?'Hide lab result':'Reveal lab result');
  if(!show){put('labText','Compare the standard cutoff with the recorded E. coli result for this visit.');return}
  const high=r[12]>235,flag=d.label==='Flagged';
  const tag=d.reason?'No prediction':high?(flag?'Caught':'Missed'):(flag?'False alert':'Correctly below');
  put('tag',tag);
  put('labText',num(r[12])+' '+r[13]+'/100 mL · '+(high?'Above':'At or below')+' the research benchmark.'+
    (d.reason?' Outside the device’s usable inputs. Excluded from scored metrics.':d.label==='Review band'?' Counting the review band would add this visit to the follow-up list.':''));
  if(r[14]!=null){
    toggle('old',true);put('old','Original V7 score '+r[14].toFixed(4)+' · '+(r[14]>=.2743?'flagged':'below cutoff')+' at 0.2743. Scores use different scales.');
  }
}
function display(){
  const a=read(),site=model.byCode.get(a.code),combo=['full','pair'].includes(a.probe);
  $('ph').disabled=!combo&&a.probe!=='ph';$('ec').disabled=!combo&&a.probe!=='ec';
  toggle('station',a.place==='station');toggle('coords',a.place==='map');
  toggle('totals',!!a.rain);
  put('siteInfo',site?formatSite(site)+'. Verify that this history is still relevant.':'Choose an exact ID or device code. Do not use a nearby station.');
  put('where',a.place==='none'?'Outside a confirmed U.S. freshwater research site, keep readings-only mode.':
    !combo&&a.place!=='station'?'V8.1 reduced probe sets use exact station profiles when selected. Otherwise they use the sensors, time and any supplied rain.':
    a.place==='map'?'Only for confirmed freshwater sites in the contiguous U.S. The coordinate box does not verify a country.':
    a.place==='station'?'Use the exact station. A profile is fixed at the 2024 cutoff.':'U.S. freshwater research only. This option does not use a station or coordinates.');
  const d=model.inspect(a);
  const demo=section==='replay'&&list.length>0;
  const edited=demo&&original!==JSON.stringify(a);
  if(edited)show=false;
  put('recordType',demo?(edited?'WHAT IF　/　EDITED':'ARCHIVE　/　U.S.'):'MANUAL INPUT');
  put('mode',d.name||'');
  $('result').dataset.label=d.label;
  put('label',d.label);put('action',labelText(d));toggle('scoreBlock',!d.reason);
  if(!d.reason){
    put('score',d.score.toFixed(4));put('review','Review ≥ '+d.review.toFixed(3));put('standard','Flag ≥ '+d.threshold.toFixed(3));
    $('needle').style.left=100*d.score+'%';
    $('band').style.left=100*d.review+'%';
    const start=100*(d.threshold-d.review)/(1-d.review)+'%';
    $('band').style.background='linear-gradient(to right,#ffe1a2 '+start+', #e69a45 '+start+')';
    put('stress',d.check==='recheck'?'Recheck · '+d.changes+' of 8 tolerance extremes change the category.':
        d.check==='near limit'?'Near a sensor limit. The full tolerance check is unavailable.':
        d.check?'Same category at all eight probe tolerance extremes. Other errors are possible.':'The tolerance check applies only to the K=1 combination probe.');
    $('stress').dataset.warn=String(['recheck','near limit'].includes(d.check));
  }else{put('score','');put('review','');put('standard','');put('stress','')}
  comparison(a,d);
}
function clearRain(){
  $('wet').checked=false;for(const key of mm)fill(key,'');
  put('rainNote','Optional cumulative millimeters ending yesterday. Leave off if any total is unknown.');
}
function openVisit(){
  show=false;
  const has=list.length>0;
  toggle('measures',has);toggle('resultCol',has);
  for(const name of ['next','prev','visit'])$(name).disabled=!has;
  if(!has){put('meta','No matching visits. Clear the search or change the collection.');return}
  $('visit').value=active;
  const r=records[list[active]],site=model.byID.get(r[0]);
  fill('temp',r[6]);fill('ph',r[7]);fill('ec',r[8]);fill('probe','full');
  fill('date',r[1]);fill('time',r[2]);fill('lat',r[10]);fill('west',-r[11]);
  fill('code',site?.[0]);fill('place',site?'station':'map');
  clearRain();
  if(r[9]){
    $('wet').checked=true;mm.forEach((id,i)=>fill(id,r[9][i]));
    put('rainNote','Prior totals in mm · '+r[17]+(r[18]==null?'':' · '+num(r[18])+' km away')+'. Ends the day before the visit.');
  }
  put('meta',(active+1)+' of '+num(list.length)+' · '+r[0]+' · '+r[4]+' · '+r[2]+' '+r[3]+' · '+sets[r[5]]+
      (r[16]==='timestamp'?' · Same time, different activity':r[16]==='activity'?' · Same activity':''));
  original=JSON.stringify(read());display();
}
function search(){
  const set=$('set').value,query=$('find').value.trim().toLowerCase();
  list=[];
  for(let i=0;i<records.length;i++){
    const r=records[i];
    if(set==='short'&&i>=10||set==='james'&&(r[5]===3||!r[15].startsWith('020802'))||set==='rivanna'&&(r[5]!==3||r[15]!=='02080204')||
       !['short','james','rivanna','all'].includes(set)&&Number(set)!==r[5])continue;
    if(query&&![r[0],r[1],r[4],model.byID.get(r[0])?.[0]||''].join(' ').toLowerCase().includes(query))continue;
    list.push(i);
  }
  active=0;
  selectOpts($('visit'),list.map((k,i)=>{
    const r=records[k];return [String(i+1).padStart(2,'0')+'　'+r[1]+'　·　'+r[0]+'　·　'+r[4],i];
  }));
  openVisit();
}
function manual(){
  show=false;original='';
  toggle('measures',true);toggle('resultCol',true);
  const d=new Date();
  fill('date',d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'));
  fill('time',d.toTimeString().slice(0,8));fill('probe','full');fill('place','none');
  for(const k of ['temp','ph','ec','code','lat','west'])fill(k,'');
  clearRain();display();
}
function stats(){
  const picked=$('group').value,riv=picked==='rivanna',group=riv?'james_test':picked,james=group==='combined',band=$('sensitive').checked?'review':'std';
  $('subset').disabled=james||riv;
  const scope=james?'james':riv?'rivanna':$('subset').value;
  const match=r=>r.cohort===group&&r.scope===scope&&r.band===band;
  const r=results.offline.find(match),interval=results.intervals.find(match);
  if(!r)throw Error('Missing scenario '+group+' '+scope);
  const omitted=r.available-r.n;
  put('cohortName',$('group').selectedOptions[0].textContent.toUpperCase()+'　/　'+(band==='review'?'INCL. REVIEW':'FLAGGED ONLY'));
  put('scopeInfo',num(+r.n)+' of '+num(+r.available)+' visits scorable across '+r.sites+' stations and '+r.basins+(+r.basins===1?' watershed. ':' watersheds. ')+
    r.profiled_rows+' used prior history. '+num(omitted)+' unscored visits included '+r.unscored_positive+' elevated results. These sit outside the metrics.');
  const cells=(id,arr)=>$(id).replaceChildren(...arr.map(([label,value,warning])=>{
    const cell=document.createElement('div'),a=document.createElement(id==='rates'?'strong':'b'),b=document.createElement('small');
    a.textContent=value;b.textContent=label;
    if(warning)cell.className='error';
    if(id==='rates')cell.append(a,b);else cell.append(b,a);return cell;
  }));
  cells('rates',[['Accuracy',pct(r.accuracy)],['Recall',pct(r.recall)],['Precision',pct(r.precision)]]);
  cells('matrix',[['Caught',r.tp],['Missed',r.fn,1],['False alerts',r.fp,1],['Correctly below',r.tn]]);
  put('caveat',r.alerts+' follow-ups for '+r.n+' scored visits. '+(interval?'95% '+(group==='james_test'?'station':'watershed')+' bootstrap interval for recall '+pct(interval.lo95)+' to '+pct(interval.hi95)+'. ':'')+
    (james?'Very few sites. Includes public records from both the archive and A.':group==='james_test'?'Public agency records paired by time, not partner results.':'No physical accuracy or safety claim.'));
}
function budgets(){
  const pick=$('budgetSet').value,w=$('budgetRain').value,band=$('budgetBand').value;
  const riv=pick==='rivanna',cohort=riv?'james_test':pick;
  $('route').querySelector('[value=known]').disabled=riv;
  if(riv&&$('route').value==='known')$('route').value='auto';
  const route=$('route').value;
  const scope=riv?'rivanna':route==='known'?'known':'all';
  const frames=results.sensors.filter(r=>r.cohort===cohort&&r.weather===w&&r.band===band&&r.scope===scope);
  const costs=['<500 target*','721–921','731–931','991–1,191','991–1,191','Existing data'];
  const body=$('budgetRows');body.replaceChildren();
  const mode=['temp','ph','ec','full'].map(id=>route==='none'?id:'auto_'+id);
  if(route==='none')mode.push('map');
  if(route==='known')mode.unshift('s_baseline');
  for(const id of mode){
    const r=frames.find(q=>q.model===id);
    const k=['temp','ph','ec','full','map','s_baseline'].indexOf(id.replace('auto_',''));
    const tr=document.createElement('tr');
    if(k===3)tr.className='picked';
    for(const [col,data] of [probeNames[k],costs[k],pct(r.accuracy),pct(r.recall),pct(r.precision),r.fn,r.fp].entries()){
      const cell=document.createElement(col?'td':'th');cell.textContent=data;tr.append(cell);
    }
    body.append(tr);
  }
  const a=frames[0];
  const note=route==='none'?'The final row adds coordinates for comparison. The first four use no location.':
    route==='known'?'The baseline uses earlier results, date, time, coordinates and any supplied rain. It is a research control only.':
    a.profiled+' had station history. Other visits used coordinates for the combination probe and no location for reduced probe sets.';
  put('priceNote','*Under ¥500 is an unconfirmed goal for a temperature demonstration. Each row uses the same '+num(+a.n)+' in-range visits at simulated register precision, including '+a.positives+' elevated results. '+note+' With rain on, only records with complete weather are scored.');
}
function directory(){
  const q=$('directory').value.trim().toUpperCase();
  const found=sites.filter(s=>s[0].includes(q)||s[1].toUpperCase().includes(q));
  const body=$('dirRows');body.replaceChildren();
  for(const [code,id,h] of found.slice(0,8)){
    const tr=document.createElement('tr');
    for(const value of [code,id,h[0].toFixed(4)+' / '+h[1].toFixed(4)]){
      const cell=document.createElement('td');cell.textContent=value;tr.append(cell);
    }
    body.append(tr);
  }
  put('dirCount',found.length?'Showing '+Math.min(8,found.length)+' of '+found.length+' matches. Refine the search for an exact ID.':'No matching profile. Never substitute a nearby station.');
}
const state={};
const controls=Array.from($('measures').querySelectorAll('input,select'));
function saveForm(){
  if(!viewBefore)return;
  state[viewBefore]={form:controls.map(i=>i.type==='checkbox'?i.checked:i.value),show,original,
    note:$('rainNote').textContent};
}
function restore(saved){
  controls.forEach((i,k)=>{if(i.type==='checkbox')i.checked=saved.form[k];else i.value=saved.form[k]});
  show=saved.show;original=saved.original;put('rainNote',saved.note);display();
}
function go(next){
  saveForm();
  section=next;
  for(const b of document.querySelectorAll('button[data-to]'))b.setAttribute('aria-pressed',String(b.dataset.to===section));
  const replay=section==='replay',bench=replay||section==='read';
  toggle('bench',bench);
  for(const key of ['proof','regions','kit'])toggle(key,key===section);
  if(bench){
    toggle('browse',replay);
    put('eyebrow',replay?'FIELD VISITS　/　U.S. FRESHWATER':'WHAT IF　/　RESEARCH ONLY');
    put('benchTitle',replay?'Replay a field visit':'Try your own readings');
    put('benchNote',replay?'Choose a U.S. record, see what V8 would have flagged, then reveal the lab result.':
      'Enter conditions manually. Choose a U.S. profile only for confirmed freshwater sites in the contiguous United States. Inputs stay in this tab.');
    put('switch',replay?'Try your own readings ↗':'Back to replay');
    put('reset',replay?'Restore visit':'Clear inputs');
    if(state[section]){
      toggle('measures',!replay||!!list.length);toggle('resultCol',!replay||!!list.length);
      restore(state[section]);
    }else if(replay)search();else manual();
    viewBefore=section;
  }
  if(section==='proof'){stats();budgets()}
  if(section==='kit')directory();
  window.scrollTo(0,0);
}
for(const b of document.querySelectorAll('button[data-to]'))b.onclick=()=>go(b.dataset.to);
$('switch').onclick=()=>go(section==='replay'?'read':'replay');
$('visit').onchange=()=>{active=Number($('visit').value);openVisit()};
for(const [btn,inc] of [['next',1],['prev',-1]])$(btn).onclick=()=>{active=(active+inc+list.length)%list.length;openVisit()};
$('set').onchange=()=>{fill('find','');search()};$('find').oninput=search;
$('reveal').onclick=()=>{show=!show;display()};
$('reset').onclick=()=>section==='read'?manual():openVisit();
$('measures').addEventListener('input',e=>{
  if(['date','lat','west','code','place'].includes(e.target.id))clearRain();
  if(mm.includes(e.target.id))put('rainNote','Edited totals in mm. Use full days before the visit.');
  if(e.target.id==='place'&&section==='read'){
    fill('lat','');fill('west','');fill('code','');
  }
  display();
});
for(const id of ['group','subset','sensitive'])$(id).onchange=stats;
for(const id of ['budgetSet','budgetRain','budgetBand','route'])$(id).onchange=budgets;
$('directory').oninput=directory;
$('jump').onclick=()=>$('result').scrollIntoView({block:'start'});
$('james').onclick=()=>{go('replay');fill('set','rivanna');fill('find','');search()};
selectOpts($('known'),sites.map(s=>[s[1],s[0]]));
put('build','V8.1 · model '+model.build);go('replay');toggle('load',false);
})();
