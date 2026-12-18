const assert=require('node:assert/strict'),fs=require('fs'),path=require('path'),{pathToFileURL}=require('url');
const {chromium}=require('playwright-core'),audit=require('../regional/audit.js');
const src=fs.readFileSync(path.resolve(__dirname,'../regional/example_laos.csv'),'utf8');
const h=audit.header,rows=src.trim().split('\n');
assert.throws(()=>audit.run(src+rows[1]+'\n',2018),/More than one/);
assert.throws(()=>audit.run(src.replace('MPN/100ML','CFU/100ML'),2018),/single count/);
assert.throws(()=>audit.run(src.replace('2011-06-15','2011-02-29'),2018),/date/);
assert.throws(()=>audit.run(src.replace('MPN/100ML','FECAL'),2018),/E. coli/);
assert.throws(()=>audit.run(src.replace('5900','<1'),2018),/exact/);
assert.throws(()=>audit.run(src,2010),/later test/);
const obs=audit.run(src,2018);
assert.equal(obs.scored,762);assert.equal(obs.stats.rate.tp,478);assert.equal(obs.stats.combo.tp,477);
assert.equal(obs.stats.combo.fp,220);assert.equal(audit.run(src,2018,'annual').stats.combo.tp,453);
const rev=rows.map((line,i)=>{
  if(i===0)return line;
  const f=line.split(',');if(f[1]>'2017-12-31')f[5]=+f[5]>235?'0':'999';return f.join(',');
}).join('\n');
for(const [name,s] of Object.entries(audit.run(rev,2018).stats)){
  const old=obs.stats[name];assert.equal(s.tp,old.fp);assert.equal(s.tn,old.fn);assert.equal(s.fp,old.tp);assert.equal(s.fn,old.tn);
}
const one=[h,...[2011,2012,2013,2018].map((y,i)=>'AB,'+y+'-03-01,25,7,150,'+(i===3?235:30)+',MPN/100ML')].join('\n');
assert.equal(audit.run(one,2018).stats.combo.precision,null);
const logHeader=fs.readFileSync(path.resolve(__dirname,'../hardware/ConradField/Log.h'),'utf8').match(/return "(sequence,local_time,[^"]+)";/)[1];
const log=[logHeader,
'1,2026-08-20 10:05:00,Combo K=1,US / station,06893830,,,21.2,7.80,760.0,65.5,66.0,66.0,66.0,station_wet,0.773527188329,0.294,0.240,Flagged,same at corners,d9119e568577',
'2,2028-02-29 10:05:00,Combo K=1,Readings only,,,,21.2,7.80,760.0,,,,,,,,,Readings only,,d9119e568577',
'3,2028-02-29 10:05:00,Combo K=1,Readings only,L000017,,,11.5,8.00,1175.0,,,,,,,,,Readings only,,d9119e568577'].join('\r\n');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 try{for(const w of [375,1140]){
   const page=await browser.newPage({offline:true,viewport:{width:w,height:870}}),web=[],errors=[];
   page.setDefaultTimeout(4700);page.on('pageerror',e=>errors.push(e.message.slice(0,170)));page.on('request',r=>{if(r.url().startsWith('http'))web.push(r.url())});
   const file=async(id,str)=>page.setInputFiles(id,{name:'sample.csv',mimeType:'text/csv',buffer:Buffer.from(str)});
   await page.goto(pathToFileURL(path.resolve(__dirname,'../Regional.html')).href);
   assert.match(await page.textContent('#gain'),/44 more/);assert.match(await page.textContent('#delta'),/1 more miss/);
   if(process.env.RENDER)await page.screenshot({path:path.join(process.env.RENDER,'regional-'+w+'.png'),fullPage:true});
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.selectOption('#policy','annual');assert(await page.isHidden('#output'));await page.click('#run');
   assert.match(await page.textContent('#gain'),/3 fewer/);
   await file('#file',one);await page.waitForFunction(()=>document.querySelector('#message').textContent.includes('File loaded'));
   await page.click('#run');assert.match(await page.textContent('#summary'),/1 of 1/);
   await file('#file',src.replace('5900',''));await page.waitForFunction(()=>document.querySelector('#message').dataset.error==='true');assert(await page.isHidden('#output'));
   await page.click('#sample');assert(await page.isVisible('#output'));
   assert.match(await page.textContent('#quotaResult'),/254 follow-ups.*4.1 more/);
   await page.click('#virginia');
   assert.match(await page.textContent('#gain'),/9 more/);
   assert.match(await page.textContent('#summary'),/1426 of 2027/);
   assert.match(await page.textContent('#quotaResult'),/475 follow-ups.*40.5 more/);
   assert.match(await page.textContent('#slots'),/146.5 caught/);
   assert.match(await page.textContent('#slots'),/187 caught/);
   assert.match(await page.textContent('#quarterRows'),/Within month304467140.3/);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   if(process.env.RENDER)await page.screenshot({path:path.join(process.env.RENDER,'va-'+w+'.png'),fullPage:true});
   await page.selectOption('#fraction','6');
   assert.match(await page.textContent('#quotaResult'),/237 follow-ups/);
   const saved=page.waitForEvent('download');await page.click('#saveCapacity');
   const workload=fs.readFileSync(await (await saved).path(),'utf8').trim().split('\r\n');
   assert.equal(workload.length,25);
   assert(workload.some(k=>k.includes('all,3,1426,304,475,combo,187,117,288')));
   await page.click('#sample');assert.match(await page.textContent('#quotaResult'),/254 follow-ups.*4.1 more/);
   await file('#log',log);await page.waitForSelector('#draft');const download=page.waitForEvent('download');
   await page.click('#draft');const draft=fs.readFileSync(await (await download).path(),'utf8').trim().split('\r\n');
   assert.deepEqual(draft,[h,'US-06893830,2026-08-20,21.2,7.80,760.0,,','L000017,2028-02-29,11.5,8.00,1175.0,,']);
   assert.deepEqual(web,[]);assert.deepEqual(errors,[]);console.log('Regional '+w+' OK');await page.close();
 }}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
