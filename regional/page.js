(()=>{
'use strict';
const $=id=>document.getElementById(id);
const put=(id,s)=>$(id).textContent=s;
const msg=(id,s,err=false)=>{put(id,s);$(id).dataset.error=String(err)};
const names={rate:'Earlier station rate',season:'History + season',combo:'History + season + sensors'};
const pc=v=>v==null?'—':(v*100).toFixed(1)+'%';
const sign=(v,label)=>{
 const many=label+(label==='miss'?'es':'s');
 return v?Math.abs(v)+' '+(v>0?'more ':'fewer ')+(Math.abs(v)===1?label:many):'No change in '+many;
};
const csv=(name,content)=>{
 const a=document.createElement('a'),url=URL.createObjectURL(new Blob([content.replace(/\r?\n/g,'\r\n')],{type:'text/csv;charset=utf-8'}));
 a.download='Conrad-'+name+'.csv';a.href=url;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
};
let input=sampleCSV,example=true,summary='',prepared='',serial=0,ledger=0;
const numeric=v=>Number.isInteger(v)?String(v):v.toFixed(1);
let capacity=null,quotaCSV='';
const fileTag=()=>example==='va'?'virginia-example':example?'laos-example':'local';
function quota(){
 if(!capacity)return;
 const den=+$('fraction').value,main=capacity[den],s=main.slots;
 const source=example==='va'?'Virginia':example?'Laos':'Local records';
 const delta=main.counts.combo.caught-main.counts.rate.caught;
 const phrase=Math.abs(delta)<.000001?'the same number of elevated results as':numeric(Math.abs(delta))+(delta>0?' more':' fewer')+' elevated results than';
 put('quotaResult',s?source+' · With '+s+' follow-ups across '+main.n+' visits, adding season and sensors caught '+phrase+' site history alone.':
   'Too few eligible visits at this limit. Increase the share or evaluate more records.');
 $('slots').replaceChildren();
 if(s)for(const [name,t] of Object.entries(main.counts)){
   const bar=document.createElement('div'),row=document.createElement('div'),label=document.createElement('b'),numbers=document.createElement('span'),rail=document.createElement('div'),fill=document.createElement('i');
   bar.className='bar';rail.className='rail';
   label.textContent=names[name];numbers.textContent=numeric(t.caught)+' caught · '+numeric(t.missed)+' missed · '+numeric(t.false)+' false alerts';
   row.append(label,numbers);fill.style.width=100*t.precision+'%';rail.append(fill);bar.append(row,rail);$('slots').append(bar);
 }
 put('quotaNote','Colored bars show the share of follow-ups that found elevated results. Pale sections show false alerts. Each rule ranks the same pool of later visits and receives the same number of slots, rounded down. Tied scores share the final slots equally, so counts can be fractional. This retrospective test ignores the cutoff above and cannot supply a real-time threshold.');
 $('quarterRows').replaceChildren();
 const spans=[...capacity.quarters,capacity.perMonth];
 for(const [i,r] of spans.entries()){
  const tr=document.createElement('tr');
  const n=['Jan – Mar','Apr – Jun','Jul – Sep','Oct – Dec','Within month'][i];
  for(const [j,v] of [n,r.events,r.slots,...Object.values(r.counts).map(t=>r.slots?numeric(t.caught):'—')].entries()){
    const cell=document.createElement(j?'td':'th');cell.textContent=v;tr.append(cell);
  }
  $('quarterRows').append(tr);
 }
 const original=$('policy').value==='frozen'&&den===3;
 const yr=+$('year').value;
 put('capCases',original&&example==='va'&&yr===2025?'In the original Virginia study the local model caught 8.5 more elevated results per 100 follow-ups than history alone. The 95% interval from 5,000 watershed resamples was +2.9 to +14.1. The 142 eligible stations span 24 watersheds.':
  original&&example===true&&yr===2018?'In this exploratory Laos study the gain was 1.6 per 100 follow-ups. The 95% interval across 5,000 station resamples ran from −0.8 to +11.3. Only seven sites were available. The direction of the gain is uncertain.':
  'An apparent gain can disappear in another season or watershed. These comparisons cannot establish performance for a new station.');
}
function exportCapacity(yr,mode){
 let out='source,first_test_year,history,group,denominator,visits,elevated,slots,method,caught,missed,false_alerts\n';
 const emit=(span,den,r)=>{
   for(const [name,t] of Object.entries(r.counts))
    out+=[fileTag(),yr,mode,span,den,r.n,r.events,r.slots,name,t.caught,r.events-t.caught,r.slots-t.caught].join(',')+'\n';
 };
 for(const den of [6,3,2])emit('all',den,capacity[den]);
 capacity.quarters.forEach((r,i)=>emit('Q'+(i+1),3,r));
 emit('within_month',3,capacity.perMonth);
 return out;
}
$('fraction').oninput=quota;
$('saveCapacity').onclick=()=>{if(quotaCSV)csv('workload',quotaCSV)};

const invalidate=()=>{
 $('sample').setAttribute('aria-pressed',String(example===true));
 $('virginia').setAttribute('aria-pressed',String(example==='va'));
 capacity=null;quotaCSV='';
 summary='';$('output').hidden=true;
 put('kind',example==='va'?'VIRGINIA　/　EXAMPLE':example?'LAOS　/　EXAMPLE':'YOUR FILE　/　LOCAL ONLY');
 put('summary','Ready for a new check');put('gain','');put('delta','');put('coverage','');
};
function run(){
 invalidate();
 try{
  const yr=Number($('year').value),mode=$('policy').value,cut=Number($('cut').value);
  if(!input)throw Error('Choose a CSV or reload the example first.');
  const r=regionalAudit.run(input,yr,mode,cut),a=r.stats.combo,b=r.stats.rate;
  msg('message','Evaluated '+r.rows.toLocaleString('en-US')+' rows locally. First test year '+yr+'. No records uploaded.');
  put('summary',r.scored+' of '+r.available+(example==='va'?' in-range':'')+' later visits scored');
  put('gain',sign(a.fp-b.fp,'false alert'));
  put('delta',sign(a.fn-b.fn,'miss')+'. Both changes compare history, season and sensors with station history alone.');
  if(example==='va'&&yr===2025&&mode==='frozen'){
    put('coverage','142 of 207 original stations scored. Of 2,104 later visits, 77 fell outside the instrument range and 601 lacked enough history. These exclusions contained 190 of 494 elevated results. The results below cover 304 elevated visits.');
  }else put('coverage',r.sites+' of '+r.allSites+' later stations included. '+(r.available-r.eligible)+' visits were outside meter limits. '+(r.eligible-r.scored)+' had too little earlier history. Together these excluded '+(r.elevated-a.tp-a.fn)+' elevated results.');
  $('rows').replaceChildren();
  summary='source,first_test_year,history,cut,method,available,scored,sites,unscored_elevated,caught,missed,false_alerts,correctly_below,accuracy,recall,precision,brier\n';
  for(const [k,m] of Object.entries(r.stats)){
    const tr=document.createElement('tr');if(k==='combo')tr.className='picked';
    for(const [idx,x] of [names[k],m.tp,m.fn,m.fp,m.tn,pc(m.accuracy),pc(m.recall),pc(m.precision),m.brier.toFixed(3)].entries()){
      const cell=document.createElement(idx?'td':'th');cell.textContent=x;tr.append(cell);
    }
    $('rows').append(tr);
    summary+=[fileTag(),yr,mode,cut,k,r.available,r.scored,r.sites,r.elevated-a.tp-a.fn,m.tp,m.fn,m.fp,m.tn,m.accuracy,m.recall,m.precision,m.brier].join(',')+'\n';
  }
  put('reading','The combined model flagged '+a.alerts+' of '+r.scored+' visits and missed '+a.fn+' of '+(a.tp+a.fn)+' elevated results. The history baseline flagged '+b.alerts+' visits and missed '+b.fn+'. '+(a.fn>=b.fn&&a.fp>=b.fp?'At this cutoff the added complexity did not reduce either type of error.':'Check both errors and the number of visits that would require follow-up.'));
  capacity=r.capacity;quotaCSV=exportCapacity(yr,mode);quota();
  $('output').hidden=false;
 }catch(e){msg('message',e.message,true);put('summary','Check the data and options');put('delta','No results were kept from the previous run.')}
}
for(const id of ['year','policy','cut'])$(id).oninput=()=>{invalidate();msg('message','Settings changed. Run the comparison again.')};
$('file').onchange=async()=>{
 const tick=++serial;const f=$('file').files[0];if(!f)return;
 input='';example=false;invalidate();put('info','No usable file selected.');
 try{
  if(f.size>6000000)throw Error('The file exceeds 6 MB.');
  const t=await f.text();if(tick!==serial)return;
  const parsed=regionalAudit.parseRows(t),years=[...new Set(parsed.map(x=>x.year))].sort((x,y)=>x-y);
  input=t;
  $('year').value=years.at(-1);
  put('info',f.name+' · '+parsed.length+' rows · '+years[0]+'–'+years.at(-1));
  msg('message','File loaded. Choose the first year reserved for testing. The last year is selected by default.');
 }catch(e){msg('message',e.message,true)}
};
$('sample').onclick=()=>{
 ++serial;$('file').value='';input=sampleCSV;example=true;$('fraction').value='3';
 $('year').value=2018;$('policy').value='frozen';$('cut').value='0.5';
 put('info','The supplied example uses 1,252 earlier and later visits at seven recurring Lao stations.');run();
};
$('virginia').onclick=()=>{
 ++serial;$('file').value='';input=virginiaCSV;example='va';$('fraction').value='3';
 $('year').value=2025;$('policy').value='frozen';$('cut').value='0.5';
 put('info','5,399 in-range Virginia records. The example already excludes 77 later visits outside meter limits, including six elevated results. See the source note below.');run();
};
$('downloadVA').onclick=()=>csv('virginia-example',virginiaCSV);
$('run').onclick=run;
$('save').onclick=()=>{if(summary)csv('regional-summary',summary)};
$('blank').onclick=()=>csv('paired-template',regionalAudit.header+'\n');
$('download').onclick=()=>csv('laos-example',sampleCSV);
$('log').onchange=async()=>{
 const tick=++ledger,f=$('log').files[0];
 prepared='';$('draft').hidden=true;if(!f)return;
 try{
  if(f.size>30000)throw Error('Choose a single V8 export with up to 32 rows.');
  const t=await f.text();if(tick!==ledger)return;
  const lines=t.replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
  if(lines[0]!==deviceHeader||lines.length>33)throw Error('Select the original CSV saved by the USB reader.');
  const data=[regionalAudit.header],ids=new Set();let repeats=0;
  for(const line of lines.slice(1)){
    const f=line.split(',');
    if(f.length!==21||!/^\d+$/.test(f[0])||!/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$/.test(f[1]))throw Error('The log contains a malformed row.');
    if(!['Combo K=1','Two probes'].includes(f[2])||!/^((L\d{1,8})|\d{6,15})$/.test(f[4]))continue;
    if(!f.slice(7,10).every(v=>/^\d+(\.\d+)?$/.test(v)))throw Error('An invalid meter value was found.');
    const id=f[4][0]==='L'?f[4]:'US-'+f[4],day=f[1].slice(0,10),key=id+'|'+day;
    if(ids.has(key))repeats++;ids.add(key);
    data.push([id,day,...f.slice(7,10),'',''].join(','));
  }
  if(data.length===1)throw Error('No tagged three-sensor visits were found. Check the site codes and probe settings.');
  prepared=data.join('\n')+'\n';$('draft').hidden=false;
  msg('fromMsg',(data.length-1)+' draft rows, '+(lines.length-data.length)+' skipped, '+repeats+' repeated station-days. US- preserves numeric codes as text. Check ID and time against the original log before matching lab results.');
 }catch(e){msg('fromMsg',e.message,true)}
};
$('draft').onclick=()=>{if(prepared)csv('pairing-draft',prepared)};
put('schema',regionalAudit.header);
run();
})();
