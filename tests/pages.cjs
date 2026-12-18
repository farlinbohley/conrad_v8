// Verify the final linked pages, then compare the embedded JavaScript with independent Python outputs.
'use strict';
const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs');
const {chromium}=require('playwright-core'),{pathToFileURL}=require('node:url');
const base=path.resolve(__dirname,'..');
function records(file){
  const [header,...lines]=fs.readFileSync(path.join(base,'results',file+'.csv'),'utf8').trim().split(/\r?\n/);
  const columns=header.split(',');
  return lines.map(s=>{const values=s.split(',');assert.equal(values.length,columns.length);return Object.fromEntries(columns.map((k,i)=>[k,values[i]]))});
}
async function checkAreas(page){
  const rank=records('agency_ranking'),within=records('agency_within'),cov=records('agency_coverage');
  const matched=records('capacity_summary');
  let total=0;
  for(const agency of ['FL','AZ','IN','MN','LAO']){
    await page.selectOption('#areaSource',agency);
    assert.equal(await page.locator('#areaBody tr').count(),3,await page.innerText('#areaNote'));
    const result=await page.evaluate(k=>{const d=areaSources[k];return regionalAudit.otherAreas(d.text,d.year)},agency);
    const coverage=cov.find(v=>v.agency===agency&&v.policy==='other');
    const first=await page.innerText('#areaHeadline');
    assert(first.includes('across '+result.common.slots+' follow-ups.'),first);
    assert((await page.innerText('#areaCoverage')).includes(coverage.eligible+' of '+coverage.later+' later visits'));
    for(const key of ['sites','areas'])assert.equal(result[key],+coverage[key==='sites'?'sites':'clusters']);
    for(const name of ['common','within','same'])for(const method of ['rate','season','combo']){
      const data=result[name],counter=name==='same'?'returning':'other';
      const r=name==='same'&&agency==='LAO'?
         matched.find(v=>v.region==='lao'&&v.group==='all'&&v.denominator==='3'&&v.method===method):
         (name==='within'?within:rank).find(v=>v.agency===agency&&v.method===method&&v.policy===counter);
      for(const key of ['n','events','slots'])assert.equal(data[key],Number(r[key]??r.visits),[name,agency,method,key].join(' '));
      assert(Math.abs(data.counts[method].caught-Number(r.caught))<1e-8,JSON.stringify([r,data.counts[method]]));
      total++;
    }
  }
  assert.equal(total,45);
  await page.selectOption('#areaSource','FL');
  const example=await page.evaluate(()=>areaSources.FL.text);
  await page.locator('#transfer summary').last().click();
  async function save(button){
    const [download]=await Promise.all([page.waitForEvent('download'),page.click(button)]);
    return fs.readFileSync(await download.path(),'utf8').replace(/\r/g,'');
  }
  assert.equal(await save('#areaDownload'),example);
  assert.equal(await save('#areaTemplate'),example.split('\n')[0]+'\n');
  await page.locator('#transfer summary').last().click();
  await page.selectOption('#areaSource','local');
  assert(await page.isHidden('#areaResults'));
  await page.fill('#areaYear','2025');
  async function upload(data){
    await page.setInputFiles('#areaFile',{name:'region.csv',mimeType:'text/csv',buffer:Buffer.from(data)});
    await page.waitForFunction(()=>document.querySelector('#areaNote').textContent.includes('File ready'));
    await page.click('#areaRun');
  }
  await upload(example);
  assert.equal(await page.locator('#areaBody tr').count(),3);
  const saved=(await save('#areaSave')).trim().split('\n');
  assert.equal(saved.length,4);
  assert.equal(saved[1],'local,2025,other,487,127,162,42,39,88,123');
  const rows=example.trim().split('\n');
  const invalid=[
    [rows[0]+'\n'+rows[1].replace(/,[^,]+$/,','),/Check area/],
    [example+rows[1].replace(/,[^,]+$/,',elsewhere'),/one area/],
    [rows.map((s,i)=>i?s.replace(/,[^,]+$/,',only'):s).join('\n'),/No area passed/],
    [example.replace(',area\n',',unknown\n'),/eight-column/]
  ];
  for(const [text,why] of invalid){
    await upload(text);
    assert(await page.isHidden('#areaResults'));
    assert.match(await page.innerText('#areaNote'),why);
  }
  await page.selectOption('#areaSource','FL');
  console.log(total+' other-area, within-area and returning-site results agree with Python. CSV round-trip and four invalid area files checked.');
}
async function workload(page){
  const fixed=records('capacity_fixed'),matched=records('capacity_summary');
  let total=0;
  for(const region of ['reserve','lao'])for(const cut of [.5,.35]){
    const results=await page.evaluate(({region,cut})=>region==='reserve'?
        regionalAudit.run(virginiaCSV,2025,'frozen',cut):regionalAudit.run(sampleCSV,2018,'frozen',cut),{region,cut});
    for(const method of ['rate','season','combo']){
      const r=fixed.find(v=>v.region===region&&v.method===method&&+v.cut===cut);
      assert.equal(results.scored,+r.n);
      for(const key of ['tp','fp','tn','fn','alerts','recall','precision','accuracy'])
        assert(Math.abs(results.stats[method][key]-Number(r[key]))<1.e-10,JSON.stringify([region,method,key]));
      total++;
      if(cut!==.5)continue;
      for(const entry of matched.filter(v=>v.region===region&&v.method===method)){
        const g=entry.group;
        if(!/^(all|within_month|Q[1-4])$/.test(g))continue;
        const data=g==='all'?results.capacity[entry.denominator]:g==='within_month'?results.capacity.perMonth:results.capacity.quarters[Number(g[1])-1];
        for(const key of ['n','events','slots'])assert.equal(data[key],Number(entry[key]),[region,method,g,key].join(' '));
        assert(Math.abs(data.counts[method].caught-Number(entry.caught))<1e-8,JSON.stringify([entry, data.counts[method]]));
        total++;
      }
    }
  }
  assert.equal(total,60);
  console.log(total+' fixed-cutoff, workload, quarter and monthly checks on the final browser calculations agree with Python.');
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
  try{
    const p=await browser.newPage({offline:true,viewport:{width:1160,height:905}}),errors=[];
    p.setDefaultTimeout(4200);
    p.on('pageerror',e=>errors.push(e.message.slice(0,120)));
    p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
    for(const name of ['Model','Sources','Markets','Regional']){
      await p.goto(pathToFileURL(path.join(base,name+'.html')).href);
      if(['Model','Sources'].includes(name)){
        assert.equal(await p.locator('article').count(),await p.locator('.list a').count());
        assert(await p.locator('article').count()>=3);
        assert.equal(await p.locator('table').count(),name==='Model'?7:2);
        assert(!/\]\(|\*\*|@@/.test(await p.innerText('body')));
        await p.locator('.list a').last().click();
        assert(new URL(p.url()).hash.startsWith('#part'));
        await p.locator('footer a').last().click();
      }else if(name==='Markets'){
        assert.equal(await p.locator('article.sheet').count(),7);
        assert.match(await p.innerText('#total'),/1,191 for 72/);
        await p.fill('#fixed','15');await p.fill('#variable','2');
        assert.match(await p.innerText('#total'),/1,350 for 72/);
        await p.fill('#visits','-1');assert.match(await p.innerText('#total'),/Check/);
        await p.fill('#visits','6');
        await p.emulateMedia({media:'print'});
        const clearances=await p.evaluate(()=>[...document.querySelectorAll('.sheet')].map(a=>{const f=a.querySelector('footer');return f.getBoundingClientRect().top-f.previousElementSibling.getBoundingClientRect().bottom}));
        assert(Math.min(...clearances)>9,JSON.stringify(clearances));
        await p.emulateMedia({media:'screen'});
      }else {await workload(p);await checkAreas(p)}
      for(const width of [1240,910,815,430,360,320]){
        await p.setViewportSize({width,height:870});
        await p.evaluate(()=>window.scrollTo(0,0));
        const overflow=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
        assert(overflow<=0,name+' overflow by '+overflow+' at '+width+'px');
        if(process.env.RENDER&&[1240,360].includes(width))
          await p.screenshot({path:path.join(process.env.RENDER,'pages-'+name+width+'.png')});
        if(name==='Regional'&&process.env.RENDER&&[1240,360].includes(width)){
          await p.evaluate(()=>document.querySelector('#transfer').scrollIntoView());
          await p.screenshot({path:path.join(process.env.RENDER,'pages-areas'+width+'.png')});
        }
      }
      console.log(name+' OK at six widths');
    }
    assert.deepEqual(errors,[]);
  }finally{await browser.close()}
})().catch(e=>{console.error(String(e.stack||e).slice(0,550));process.exitCode=1});
