(()=>{
'use strict';
const $=id=>document.getElementById(id);
const put=(id,v)=>$(id).textContent=String(v);
const api=pilotTools(fieldModel(JSON.parse($('weights').textContent)),deviceHeader);
const pct=x=>x===null?'—':(100*x).toFixed(1)+'%';
const msg=(text,problem=false)=>{put('feedback',text);$('feedback').dataset.error=String(problem)};
function save(name,body){
  const a=document.createElement('a');
  const url=URL.createObjectURL(new Blob([body.replace(/\r?\n/g,'\r\n')],{type:'text/csv;charset=utf-8'}));
  a.href=url;a.download='Conrad-'+name+'.csv';document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
const add=(target,values,isHeader=false)=>{
  const tr=isHeader?$(target):document.createElement('tr');
  for(const [k,v] of values.entries()){
    const cell=document.createElement(isHeader||k===0?'th':'td');cell.textContent=v;tr.append(cell);
  }
  if(!isHeader)$(target).append(tr);
};
let generation=0,output=null,example=false;
function reset(clear=false){
  ++generation;
  output=null;example=false;$('output').hidden=true;
  for(const k of ['tagRows','usRows','columns'])$(k).replaceChildren();
  for(const k of ['source','probe','matched','percent','missing','elevated','overlap','unique','collect','savings','pairNote','study','tagNote'])put(k,'');
  if(clear){
    $('ledger').value=$('backups').value='';$('region').value='log';
    msg('Choose a visit register and all saved exports from one device.');
  }
  $('accepted').checked=false;$('cert').hidden=$('region').value!=='us';
}
function show(result,demo=false){
  output=result;example=demo;
  const {total:t,us}=result;
  put('source',demo?'Simulated exports　/　Rivanna archive':us?'Your pilot　/　U.S. retrospective':'Your pilot　/　Log quality only');
  put('probe',result.probe||'No exact device match');
  put('matched',t.paired+' / '+t.scheduled);put('percent',pct(t.paired/t.scheduled)+' complete');
  put('missing',t.labeled-t.paired);put('elevated',t.unpairedElevated+' elevated without a paired log');
  put('overlap',result.repeats);put('unique',result.unique+' distinct device records');
  put('collect',t.logged+' exact tag and time matches. '+(t.scheduled-t.logged)+' planned visits without an exact match. '+
      (t.scheduled-t.labeled)+' missing independent reports. '+
      result.extra+' unused tagged readings, '+result.visible+' records from a scoring mode and '+result.untagged+' untagged logs excluded.');
  put('savings',t.timed?('Across '+t.timed+' timed pairs the device averaged '+Math.abs(t.seconds/t.timed).toFixed(1)+' seconds '+(t.seconds>=0?'faster':'slower')+' for data entry.'):
      'No matched entry times available. Time savings have not been established.');
  $('paired').hidden=!result.paired3;
  $('issues').hidden=result.files.issues.trim().split('\n').length<2;
  put('pairNote',result.paired3+' matched three-sensor pairs. '+(demo?'This simulated workflow uses public Water Quality Portal reports from 11 sites. No device, purchase or partnership was involved.':'Check the time draft against visit IDs before adding independent results. Retain all exceptions.'));
  $('us').hidden=!us;
  if(us){
    put('study',t.scored+' of '+t.paired+' paired visits scored. '+(t.paired-t.scored)+' paired visits lacked a confirmed location. '+t.review.unscoredElevated+' of '+t.elevated+' elevated reports had no score. '+(t.scored?'':'No score comparison is available.'));
    for(const [k,title] of [['standard','Standard flags'],['review','Include review']]){
      const r=t[k];add('usRows',[title,...(t.scored?[r.alerts,r.tp,r.fn,r.fp,pct(r.recall),pct(r.precision)]:Array(6).fill('—'))]);
    }
  }
  add('columns',['Tag','Planned','Logs','Reports','Paired','Elevated',...(us?['Scored','Caught','Missed','False alerts']:[])],true);
  for(const x of result.sites)add('tagRows',[x.tag,x.scheduled,x.logged,x.labeled,x.paired,x.elevated,...(us?[x.scored,...(x.scored?[x.review.tp,x.review.fn,x.review.fp]:['—','—','—'])]:[])]);
  put('tagNote','Elevated counts include all exact independent reports above 235. '+(us?'The last three columns count only scored visits, with the review band included.':'No U.S. scores calculated.'));
  $('output').hidden=false;
  $('output').scrollIntoView({block:'start'});
}
function count(){
  try{
    const sites=Number($('sites').value),weeks=Number($('weeks').value);
    api.plan($('start').value||'2027-01-01',sites,weeks);
    put('plan','Save '+(sites*weeks)+' planned visits ↓');$('plan').disabled=false;
    put('planNote',$('start').value?'Save a dated copy before any trial results arrive.':'Choose a first date to generate your CSV.');
  }catch(e){$('plan').disabled=true;put('planNote',e.message)}
}
for(const id of ['sites','weeks','start'])$(id).oninput=count;
$('plan').onclick=()=>{
  try{save('schedule',api.plan($('start').value,Number($('sites').value),Number($('weeks').value)))}
  catch(e){put('planNote',e.message);$('start').focus()}
};
for(const id of ['ledger','backups','region'])$(id).onchange=()=>{
  reset();msg('Selection changed. Run the check to update the summary.');
};
$('accepted').onchange=()=>{const ok=$('accepted').checked;reset();$('accepted').checked=ok;msg('Run the check to update the summary.')};
$('clear').onclick=()=>reset(true);
$('sample').onclick=()=>{
  reset(true);
  try{
    const files=JSON.parse($('example').textContent);
    msg('Demonstration only. Four simulated exports cover 118 public visits to 11 Rivanna stations. Your files are separate.');
    show(api.run(files.schedule,files.backups,true),true);
  }catch(e){msg(e.message,true)}
};
$('run').onclick=async()=>{
  const accepted=$('accepted').checked,us=$('region').value==='us';
  reset();$('accepted').checked=accepted;
  const tick=generation;
  try{
    if(us&&!accepted)throw Error('Verify the study conditions before running the U.S. comparison.');
    const f=$('ledger').files[0],logs=Array.from($('backups').files);
    if(!f||!logs.length)throw Error('Select both a schedule and one or more USB exports.');
    if(f.size>4000000||logs.length>500||logs.some(x=>x.size>30000))throw Error('Choose a register up to 4 MB and at most 500 original exports.');
    const [schedule,...texts]=await Promise.all([f,...logs].map(file=>file.text()));
    if(tick!==generation)return;
    const result=api.run(schedule,texts,us);
    msg('Checked '+logs.length+' files against your visit register. No upload.');
    show(result);
  }catch(e){if(tick===generation)msg(e.message,true)}
};
for(const k of ['draft','issues','paired','summary'])$(k).onclick=()=>{
  if(!output)return;
  save((example?'archive-example-':'pilot-')+k,output.files[k]);
};
count();
})();
