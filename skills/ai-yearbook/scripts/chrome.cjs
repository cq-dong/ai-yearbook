/** Read-only test of a newly generated replay in a new headless Chrome.
 * Uses private child pipes, a disposable profile and no debugging port. */
'use strict';
const fs=require('fs'),os=require('os'),path=require('path'),{spawn}=require('child_process'),{pathToFileURL}=require('url');
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
module.exports=async function fallback(report,bin,save){
 if(!bin){console.log('SKIP 请配置 BROWSER_PATH 指向 Chrome，或直接手动验收。');return 3}
 const text=fs.readFileSync(report,'utf8');
 if(!text.includes('const bookData=')||!text.includes('id="book"'))throw Error('仅适用于本 Skill 刚生成的 HTML');
 if(save)fs.mkdirSync(save,{recursive:true,mode:0o700});
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'yearbook-check-'));
 const c=spawn(bin,['--headless=new','--no-first-run','--no-default-browser-check','--disable-extensions','--disable-background-networking','--disable-sync','--mute-audio','--remote-debugging-pipe','--user-data-dir='+dir,'about:blank'],{stdio:['ignore','ignore','ignore','pipe','pipe']});
 const closed=new Promise(resolve=>{c.once('exit',resolve);c.once('error',resolve)});
 const pending=new Map(),issues=[];
 let id=0,remain='',step=0,session='';
 function send(method,params={},target=session){
  return new Promise((ok,fail)=>{
   const n=++id;
   const timer=setTimeout(()=>{pending.delete(n);fail(Error('浏览器检测超时 '+method))},12000);
   pending.set(n,m=>{clearTimeout(timer);if(m.error)fail(Error('浏览器检测失败 '+method));else ok(m.result)});
   c.stdio[3].write(JSON.stringify({method,params,id:n,...(target?{sessionId:target}:{})})+'\0')
  })
 }
 c.stdio[3].on('error',()=>{});
 c.stdio[4].setEncoding('utf8');
 c.stdio[4].on('data',chunk=>{
  const parts=(remain+chunk).split('\0');remain=parts.pop();
  for(const part of parts){
   if(!part)continue;const m=JSON.parse(part);
   if(pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id);continue}
   if(m.sessionId!==session)continue;
   const p=m.params;
   if(m.method==='Runtime.exceptionThrown')issues.push([step,'脚本报错']);
   if(m.method==='Network.requestWillBeSent'&&/^https?:/.test(p.request.url))issues.push([step,'访问外部网址']);
  }
 });
 async function read(expression){
  const r=await send('Runtime.evaluate',{expression,returnByValue:true});
  if(r.exceptionDetails)throw Error('无法读取第 '+step+' 页的状态');
  return r.result.value
 }
 try{
  const {targetId}=await send('Target.createTarget',{url:'about:blank'});
  session=(await send('Target.attachToTarget',{targetId,flatten:true})).sessionId;
  for(const method of ['Page.enable','Runtime.enable','Network.enable'])await send(method);
  await send('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  await send('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
  for(const [width,height] of [[390,844],[1366,850]]){
   await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
   await send('Page.navigate',{url:pathToFileURL(path.resolve(report)).href+'?view='+width});
   await wait(380);
   let count=0,scenes=0;
   for(let i=0;i<40&&!count;i++){
    count=await read("document.readyState==='complete'&&document.querySelectorAll('#dots button').length");
    if(!count)await wait(125)
   }
   if(!count)throw Error('未读取到章节。');
   for(step=1;step<=count;step++){
    if(step>1)await read("document.querySelector('"+(step===2?'#muteStart':'#next')+"').click()");
    await wait(140);
    const result=await read(`(()=>{const s=document.querySelector('section.on');
     const clip=[...s.querySelectorAll('iframe,h1,h2,button,canvas')].some(e=>{const r=e.getBoundingClientRect();return r.width&&(r.left<-2||r.top<0||r.right>innerWidth+2||r.bottom>innerHeight+2)});
     return {page:+document.querySelector('#current').textContent,stage:!!s.querySelector('iframe'),clip}
    })()`);
    if(result.clip||result.page!==step)issues.push([width,step,'翻页或尺寸异常']);
    if(await read("!!document.querySelector('section.on .cproof')")){
     if(!await read("(()=>{document.querySelector('section.on .cproof').click();const d=document.querySelector('#readOriginal');const n=d?.open&&d.querySelectorAll('.citation').length;d?.close();return !!n})()"))issues.push([width,step,'未显示本页引文']);
    }
    if(result.stage){
     scenes++;
     let controls=0;
     for(let retry=0;retry<15&&!controls;retry++){
      controls=await read("Number(document.querySelector('section.on iframe').dataset.controls)||0");
      if(!controls)await wait(90)
     }
     if(!controls)issues.push([width,step,'未检测到自绘控件']);
     if(await read("document.querySelector('section.on iframe').dataset.failed==='true'"))issues.push([width,step,'自绘幕脚本异常']);
    }
    if(save){
     const {data}=await send('Page.captureScreenshot',{format:'png'});
     fs.writeFileSync(path.join(save,width+'-'+step+'.png'),Buffer.from(data,'base64'),{mode:0o600});
    }
   }
   console.log(JSON.stringify({width,count,scenes}))
  }
  if(issues.length)console.log(JSON.stringify(issues));
  return issues.length?1:0
 }finally{
  if(c.exitCode===null)c.kill('SIGTERM');
  await Promise.race([closed,wait(1500)]);
  if(c.exitCode===null&&!c.signalCode)c.kill('SIGKILL');
  await closed;fs.rmSync(dir,{recursive:true,force:true,maxRetries:5});
 }
};
