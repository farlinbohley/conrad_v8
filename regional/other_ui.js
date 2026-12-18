// Independent panel for new locations. Changing the returning-site experiment never alters this split.
(()=>{
'use strict';
const $=id=>document.getElementById(id);
const put=(id,v)=>$(id).textContent=v;
const message=(s,problem=false)=>{put('areaNote',s);$('areaNote').dataset.error=String(problem)};
const show=v=>Number(v.toFixed(2)).toString();
const header=regionalAudit.header+',area';
let result='',selection=areaSources.FL,ticket=0;
function save(label,s){
  const a=document.createElement('a'),url=URL.createObjectURL(new Blob([s.replace(/\r?\n/g,'\r\n')],{type:'text/csv;charset=utf-8'}));
  a.href=url;a.download='Conrad-areas-'+label+'.csv';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
}
function clear(){
  result='';$('areaResults').hidden=true;$('areaBody').replaceChildren();
  put('areaHeadline','');put('areaCoverage','');put('areaRead','');
}
function compare(){
  clear();
  const key=$('areaSource').value,yr=+$('areaYear').value;
  try{
    if(!selection)throw Error('Select the paired eight-column file first.');
    const r=regionalAudit.otherAreas(selection.text,yr),a=r.common;
    if(!a.slots)throw Error('Too few later visits to allocate one follow-up in three.');
    const source=$('areaSource').selectedOptions[0].textContent;
    const diff=a.counts.combo.caught-a.counts.season.caught;
    const delta=Math.abs(diff)<1e-6?'the same number of':show(Math.abs(diff))+(diff>0?' more':' fewer');
    put('areaHeadline',source+' · With sensors, the model caught '+delta+' elevated results across '+a.slots+' follow-ups.');
    const count=r.total+selection.outside;
    put('areaCoverage',r.scored+' of '+count+' later visits met the new-area requirements, across '+r.sites+' sites in '+r.areas+' areas. '+
        (selection.outside+r.total-r.valid)+' were outside the instrument range. '+(r.valid-r.scored)+' lacked enough history elsewhere. These exclusions contained '+
        (r.high+selection.high-a.events)+' elevated reports.');
    result='source,first_test_year,design,n,events,slots,season_caught,combo_caught,combo_missed,combo_false_alerts\n';
    const rows=[['Other areas only','other',a],['Separate limit per area','within',r.within],['Returning sites','returning',r.same]];
    for(const [name,id,x] of rows){
      const tr=document.createElement('tr');if(id==='other')tr.className='picked';
      const cells=[name];
      if(x){
        const s=x.counts.season.caught,c=x.counts.combo.caught;
        const values=[x.n,x.events,x.slots,s,c,x.events-c,x.slots-c];
        result+=[key,yr,id,...values].join(',')+'\n';
        cells.push(...values.map((v,i)=>x.slots||i<3?show(v):'—'));
      }else cells.push(...Array(7).fill('—'));
      cells.forEach((v,i)=>{const el=document.createElement(i?'td':'th');el.textContent=v;tr.append(el)});
      $('areaBody').append(tr);
    }
    put('areaRead',key==='LAO'?'The seven Lao stations serve as separate groups in this sensitivity check. They are not necessarily independent catchments. The exercise uses earlier published observations and cannot validate another country.':
      key==='local'?'Check how your area IDs were assigned. Connected rivers or different laboratory methods can invalidate a split. The estimates do not establish fitness for a new site.':
      'The U.S. file contains one reporting network, with one state abbreviation for convenience. It cannot represent its entire state. Each area is an eight-digit watershed. Only in-range records are in the example CSV.');
    $('areaResults').hidden=false;message('Checked '+source+' · first test year '+yr+' · one follow-up in three. All calculations ran locally.');
  }catch(e){message(e.message,true)}
}
function select(){
  ++ticket;clear();$('areaFile').value='';
  const key=$('areaSource').value,own=key==='local';
  $('areaUpload').hidden=!own;$('areaYear').disabled=!own;$('areaDownload').hidden=own;
  selection=own?null:areaSources[key];$('areaYear').value=own?'':selection.year;
  if(own)message('Add an area code in the eighth column. Choose the first later year for the study.');
  else compare();
}
$('areaSource').onchange=select;
$('areaYear').oninput=()=>{clear();message('Run the comparison again for this split.')};
$('areaFile').onchange=async()=>{
  clear();selection=null;
  const token=++ticket,f=$('areaFile').files[0];
  if(!f)return;
  try{
    if(f.size>6000000)throw Error('Choose a CSV under 6 MB.');
    const text=await f.text();if(token!==ticket)return;
    selection={text,outside:0,high:0};message('File ready. Choose a test year and compare areas.');
  }catch(e){message(e.message,true)}
};
$('areaRun').onclick=compare;
$('areaDownload').onclick=()=>{if(selection&&$('areaSource').value!=='local')save($('areaSource').value+'-example',selection.text)};
$('areaTemplate').onclick=()=>save('template',header+'\n');
$('areaSave').onclick=()=>{if(result)save($('areaSource').value+'-results',result)};
select();
})();
