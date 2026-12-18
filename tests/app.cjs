const {chromium}=require('playwright-core');
const path=require('path'),{pathToFileURL}=require('url'),assert=require('node:assert/strict');
(async()=>{
 const root=path.resolve(__dirname,'../..');
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 try{
  for(const w of [1240,375,820,320]){
   const page=await browser.newPage({offline:true,viewport:{width:w,height:w===1240?925:845}});
   page.setDefaultTimeout(4500);
   const errors=[],web=[],txt=s=>page.textContent('#'+s),click=s=>page.click('#'+s),go=s=>page.click('button[data-to="'+s+'"]'),choose=(k,v)=>page.selectOption('#'+k,v),fill=(k,v)=>page.fill('#'+k,String(v));
   const shot=async n=>{if(process.env.RENDER&&[1240,375].includes(w))await page.screenshot({path:path.join(process.env.RENDER,'v8-'+w+'-'+n+'.png'),fullPage:true})};
   const bounds=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),w+' overflow');
   page.on('pageerror',e=>errors.push(e.message.slice(0,200)));page.on('request',r=>{if(r.url().startsWith('http'))web.push(r.url())});
   await page.goto(pathToFileURL(path.join(root,'Conrad V8.html')).href);
   assert.deepEqual(errors,[]);
   await bounds();await shot('replay');
   assert.equal(await txt('score'),'0.7735');
   for(const [i,status] of ['Caught','Correctly below','False alert','Missed'].entries()){
     if(i)await click('next');await click('reveal');assert.equal(await txt('tag'),status);
   }
   await fill('ph',8.7);assert(await page.isHidden('#reveal'));assert.equal(await txt('tag'),'Edited inputs');
   await click('reset');assert(await page.isVisible('#reveal'));
   await page.uncheck('#wet');assert.equal(await txt('mode'),'station_dry');
   await choose('set','all');assert.equal(await page.locator('#visit option').count(),4603);
   await fill('find','xyzxyzxy');assert(await page.isHidden('#measures'));
   await fill('find','06893830');assert(await page.isVisible('#measures'));
   await choose('set','2');assert.equal(await page.locator('#visit option').count(),583);
   await go('read');assert.equal(await txt('label'),'Readings only');
   await fill('temp','25.5');await fill('ph','6.75');await fill('ec','445.6');
   assert.equal(await txt('label'),'Readings only');
   await choose('place','station');await fill('code','06893830');
   assert.equal(await txt('mode'),'station_dry');await fill('ec',2000);assert.equal(await txt('label'),'Readings only');
   await fill('ec',500);await page.check('#wet');
   for(const [key,value] of Object.entries({d1:3,d2:2,d3:3,d7:8}))await fill(key,value);
   assert.equal(await txt('label'),'Readings only');await fill('d2',3);assert.equal(await txt('mode'),'station_wet');
   await choose('probe','ph');assert.equal(await txt('mode'),'s_ph_wet');
   await choose('probe','full');await choose('place','map');
   assert(!(await page.isChecked('#wet')));await fill('lat',22);await fill('west',114);assert.equal(await txt('label'),'Readings only');
   await fill('lat',37);await fill('west',77);assert.equal(await txt('mode'),'map_dry');await bounds();
   await go('proof');await bounds();await shot('performance');
   assert.match(await txt('rates'),/78\.5%/);assert.match(await txt('matrix'),/106/);
   for(const a of ['archive','transfer','regional_test','james_test','rivanna'])for(const b of ['all','known','unknown']){
     await choose('group',a);if(a!=='rivanna')await choose('subset',b);
     for(const v of [true,false]){
       await page.setChecked('#sensitive',v);assert.doesNotMatch(await txt('rates'),/NaN/);
     }
   }
   assert.deepEqual(await page.locator('#sensorRows').locator('xpath=../thead/tr/th').allTextContents(),
       ['Model inputs','Accuracy','Recall','Precision','Missed','False alerts']);
   assert.equal(await page.locator('#sensorRows tr:first-child > *').count(),6);
   await choose('group','combined');assert(await page.isDisabled('#subset'));
   for(const a of ['archive','transfer','regional_test','james_test','rivanna'])for(const b of ['wet','dry'])for(const v of ['standard','review']){
     await choose('sensorSet',a);await choose('sensorRain',b);await choose('sensorBand',v);
     assert.equal(await page.locator('#sensorRows tr').count(),4);assert.doesNotMatch(await txt('sensorRows'),/NaN/);
   }
   await choose('sensorSet','james_test');
   await choose('route','known');assert.equal(await page.locator('#sensorRows tr').count(),5);
   await choose('route','none');assert.equal(await page.locator('#sensorRows tr').count(),5);
   await go('read');assert.equal(await txt('mode'),'map_dry');
   await go('regions');await bounds();await shot('regions');await click('james');
   assert.equal(await page.locator('#visit option').count(),118);await choose('set','james');assert.equal(await page.locator('#visit option').count(),68);
   await fill('find','BRO001.35');assert.equal(await txt('label'),'Readings only');await click('reveal');assert.equal(await txt('tag'),'No prediction');
   await go('kit');await bounds();await shot('kit');await fill('directory','06893830');
   assert.equal(await page.locator('#dirRows tr').count(),1);
   await go('replay');assert.equal(await txt('tag'),'No prediction');
   assert.deepEqual(errors,[]);assert.deepEqual(web,[]);
   console.log('App '+w+' passed');await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
