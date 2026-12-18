const {chromium}=require('playwright-core');
const path=require('path'), {pathToFileURL}=require('url');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 try{
  const page=await browser.newPage({offline:true});
  await page.goto(pathToFileURL(path.join(__dirname,'Shenzhen.html')).href);
  await page.emulateMedia({media:'print'});
  const gap=await page.evaluate(async()=>{await document.fonts.ready;return [...document.querySelectorAll('article')].map(a=>{const b=a.querySelector('footer');return b.getBoundingClientRect().top-b.previousElementSibling.getBoundingClientRect().bottom})});
  console.log('footer clearances',gap);
  await page.pdf({path:path.join(__dirname,'../output/pdf/Shenzhen.pdf'),preferCSSPageSize:true,printBackground:true,tagged:true});
  if(Math.min(...gap)<8)process.exitCode=1;
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
