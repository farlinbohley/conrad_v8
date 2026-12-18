const {chromium}=require('playwright-core'),assert=require('node:assert/strict');
const path=require('path'),{pathToFileURL}=require('url');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 try{
   const p=await browser.newPage({offline:true,viewport:{width:1150,height:965}});
   await p.goto(pathToFileURL(path.join(__dirname,'../Markets.html')).href);
   assert.match(await p.textContent('#total'),/1,191 for 72/);
   await p.fill('#variable','2');await p.fill('#fixed','15');assert.match(await p.textContent('#total'),/1,350 for 72/);
   await p.setViewportSize({width:360,height:810});assert(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
   await p.setViewportSize({width:1150,height:965});await p.emulateMedia({media:'print'});
   const gap=await p.evaluate(async()=>{await document.fonts.ready;return [...document.querySelectorAll('.sheet')].map(a=>{const b=a.querySelector('footer');return Math.round(b.getBoundingClientRect().top-b.previousElementSibling.getBoundingClientRect().bottom)})});
   console.log('footer clearances',gap);
   await p.pdf({path:path.join(__dirname,'../output/pdf/Markets.pdf'),preferCSSPageSize:true,printBackground:true,tagged:true});
   if(Math.min(...gap)<9)process.exitCode=1;
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
