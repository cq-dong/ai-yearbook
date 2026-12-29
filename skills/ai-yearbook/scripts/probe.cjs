/** Optional local smoke test for a report you just generated. No package downloads. */
'use strict';
const path=require('path'),fs=require('fs'),os=require('os'),{pathToFileURL}=require('url');
const report=process.argv[2],save=process.argv[3];
if(!report||!fs.existsSync(report)){console.error('node scripts/probe.cjs OUT/replay.html [WORK/screens]');process.exit(2)}
function getDriver(){
 for(const p of [process.env.PLAYWRIGHT_MODULE,'playwright','playwright-core'].filter(Boolean)){
  try{return require(p)}catch{}
 }
 return null;
}
const driver=getDriver();
const browserPath=[process.env.BROWSER_PATH,driver?.chromium.executablePath(),'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/chromium','/usr/bin/google-chrome',
 path.join(process.env.PROGRAMFILES||'C:/Program Files','Google/Chrome/Application/chrome.exe')].find(p=>p&&fs.existsSync(p));
if(!driver){require('./chrome.cjs')(report,browserPath,save).then(x=>process.exitCode=x).catch(e=>{console.error(String(e).slice(0,260));process.exitCode=2});return;}
if(save)fs.mkdirSync(save,{recursive:true,mode:0o700});
(async()=>{
 const b=await driver.chromium.launch({headless:true,executablePath:browserPath});
 const problems=[];
 try{
  for(const [width,height] of [[390,844],[1366,850]]){
   const page=await b.newPage({viewport:{width,height},reducedMotion:'reduce',offline:true});
   page.setDefaultTimeout(8000);let n=0;
   page.on('pageerror',e=>problems.push([width,n,String(e).slice(0,120)]));
   page.on('request',r=>{if(/^https?:/.test(r.url()))problems.push([width,n,'external request'])});
   await page.goto(pathToFileURL(path.resolve(report)).href);
   const count=await page.locator('#dots button').count();let scenes=0;
   if(!count)throw Error('页面没有可访问的章节');
   for(n=1;n<=count;n++){
    if(n===2)await page.locator('#muteStart').click();
    else if(n>2)await page.locator('#next').click();
    const sec=page.locator('section.on');
    await page.waitForTimeout(95);
    const stage=sec.locator('iframe');
    if(await stage.count()){
     scenes++;
     const f=await (await stage.elementHandle()).contentFrame();
     await f.waitForSelector('button, input, [role=button], [role=slider], details, select',{state:'attached'});
     const bad=await f.evaluate(()=>[document.body.scrollWidth,document.body.scrollHeight,document.querySelectorAll('button,input,select,details,[role=button],[role=slider]').length]);
     if(bad[0]>362||bad[1]>342)problems.push([width,n,'检查画布尺寸与装饰溢出',bad]);
     await sec.locator('.stageTools button').last().click();
     if(!await page.locator('#readOriginal[open] .citation').count())problems.push([width,n,'无原话']);
     await page.locator('#readOriginal button').click();
    }
    const beat=sec.locator('.beat');
    if(await beat.count()){
     const ticks=beat.locator('.beatPath button');
     await ticks.last().click();
     if(await ticks.last().getAttribute('aria-pressed')!=='true')problems.push([width,n,'未能揭晓末条']);
     if(await beat.locator('.beatQuote').count()!==1)problems.push([width,n,'缺少故事原话']);
     if(await beat.evaluate(e=>e.scrollWidth>e.clientWidth+2))problems.push([width,n,'故事卡超宽']);
     await beat.locator('.beatBack').click();
     await ticks.first().click();
    }
    const months=sec.locator('.monthRail button');
    if(await months.count()){
     if(await months.count()!==12)problems.push([width,n,'日历未覆盖十二个月']);
     const original=await months.evaluateAll(buttons=>buttons.findIndex(b=>b.getAttribute('aria-pressed')==='true'));
     for(let m=0;m<12;m++){
      await months.nth(m).click();
      if((await months.nth(m).getAttribute('aria-pressed'))!=='true')problems.push([width,n,m+1,'选月失败']);
      const items=await sec.locator('.monthRow').count();
      if(Boolean(items)!==await sec.locator('.cproof').isEnabled())problems.push([width,n,m+1,'引文入口状态错误']);
      if(await sec.locator('.monthBook').evaluate(el=>el.scrollWidth>el.clientWidth+2))problems.push([width,n,m+1,'月历超宽']);
     }
     await months.nth(original).click();
    }
    if(await sec.locator('.cproof').count()){
     await sec.locator('.cproof').click();
     if(!await page.locator('#readOriginal[open] .citation').count())problems.push([width,n,'未显示本页引文']);
     await page.locator('#readOriginal button').click();
    }
    const clip=await sec.evaluate(s=>[...s.querySelectorAll('h1,h2,p,button,iframe,canvas')].filter(e=>{
      const r=e.getBoundingClientRect();return r.width&&(r.left < -2||r.right>innerWidth+2||r.top<document.querySelector('header').offsetHeight-5||r.bottom>innerHeight-document.querySelector('footer').offsetHeight+5)
    }).map(e=>e.tagName+'.'+e.className));
    if(clip.length)problems.push([width,n,'可能越界',clip]);
    if(save)await page.screenshot({path:path.join(save,width+'-'+n+'.png')});
   }
   console.log(JSON.stringify({width,count,scenes}));await page.close()
  }
 }finally{await b.close()}
 if(problems.length){console.log(JSON.stringify(problems));process.exitCode=1}
})().catch(e=>{console.error(String(e).slice(0,360));process.exitCode=2});
