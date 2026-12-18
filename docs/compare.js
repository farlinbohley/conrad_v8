// The shopping tool embeds aggregate tables only. No model is fitted to quotes.
function showComparison(){
  const key=$('#sample').value,item=optionsData[key],device=item.method==='device';
  const rule=$('#costRule');
  rule.disabled=!device;
  if(!device)rule.value='limit';
  const limited=rule.value==='limit',probe=+$('#build').value;
  const number=x=>x.toLocaleString('en-US',{maximumFractionDigits:2});
  const signed=x=>(x>0?'+':'')+x.toFixed(1);
  const plural=key.endsWith('_networks');
  const labels=['All three','pH + temp','EC + temp','Temp only'];
  const cost=['¥991–1,191','¥721–921','¥731–931','Get quote'];
  const outcome=name=>limited?[item.limit[name],item.slots]:item[rule.value][name];
  const title=device?'V8 device simulation':item.method==='returning'?'Local study at repeat sites':'Local study with each area held out';
  $('#panelInfo').textContent=title+' · '+number(item.events)+' elevated results in '+number(item.n)+' eligible visits.';
  const target=$('#kitStats');target.replaceChildren();
  for(const [i,name] of ['full','ph','ec','temp'].entries()){
    const [caught,slots]=outcome(name);
    const tr=document.createElement('tr'),th=document.createElement('th'),tag=document.createElement('small');
    th.scope='row';th.textContent=labels[i];tag.textContent=cost[i];th.append(tag);tr.append(th);
    for(const n of [caught,item.events-caught,slots-caught,slots]){
      const cell=document.createElement('td');cell.textContent=number(n);tr.append(cell);
    }
    if(i===probe){
      tr.className='active';
      const recall=number(100*caught/item.events);
      $('#selectedResult').textContent=labels[i]+' caught '+number(caught)+' of '+number(item.events)+' elevated results ('+recall+'%). '+
        'Of '+number(slots)+' follow-ups, '+number(slots-caught)+' were false alerts.';
    }
    target.append(tr);
  }
  let text=limited?'Each kit gets one follow-up per three eligible visits, rounding down'+(plural?' in each network.':'.'):
    'Each kit uses its own V8 cutoff, so some kits flag many more visits than others.';
  if(device){
    text+=' At sites without a saved profile only the full kit uses coordinates. Without those coordinates, it would catch '+
       number(outcome('control')[0])+' in '+number(outcome('control')[1])+' follow-ups.';
  }else{
    text+=' These models use earlier regional records and season. They run separately from the device. Season with '+
       (item.method==='returning'?'site history':'only other areas for training')+' caught '+number(item.limit.season)+' without sensors.';
  }
  if(limited&&item.ci){
    const [effect,lo,hi]=item.ci;
    text+=' The full kit’s change versus pH + temperature was '+signed(effect)+' catches per 100 follow-ups (95% interval '+signed(lo)+' to '+signed(hi)+').';
  }
  $('#explainPrice').textContent=text;
  const skipped=item.available-item.n;
  $('#priceLimits').textContent=(skipped?number(skipped)+' of '+number(item.available)+' visits did not qualify, including '+number(item.unscored_high)+' elevated results. ':'')+
     (key.endsWith('_LAO')?'Seven Lao sites only. Keep the device in readings-only mode. ':'')+
     (limited?'Tied ranks share credit. ':'')+'These are exploratory comparisons. No physical sensor errors were simulated.';
}
$('#costRule').onchange=showComparison;
$('#sample').onchange=showComparison;
function openComparison(){
  if(location.hash==='#compare')$('#compare').open=true;
}
window.addEventListener('hashchange',openComparison);
openComparison();
