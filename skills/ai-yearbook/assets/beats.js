// A scene has only the reviewed excerpts in the report, never the private transcript.
function buildBeat(sec,stack,page){
 const refs=page.refs,mode=page.action,final=refs.length-1;
 const labels={reveal:'下一句',timeline:'对话放映机',compare:'前后对照',relay:'换个窗口',repeat:'重复回放'};
 const panel=node(stack,'div','beat panel '+mode);
 const head=node(panel,'div','beatHead');
 node(head,'strong','',labels[mode]);
 const indicator=node(head,'span');
 const screen=node(panel,'div','beatScreen');
 screen.setAttribute('aria-live','polite');
 const path=node(panel,'div','beatPath');
 const ticks=refs.map((r,i)=>{
   const b=node(path,'button');
   b.setAttribute('aria-label','查看第 '+(i+1)+' 条');
   node(b,'i');
   node(b,'span','',mode==='relay'?r.source:mode==='timeline'?r.stamp.slice(6):r.who);
   b.onclick=()=>{pause();paint(i)};
   return b
 });
 const controls=node(panel,'div','beatFoot');
 const previous=node(controls,'button','beatBack','‹');
 previous.setAttribute('aria-label','上一条');
 const main=node(controls,'button','beatGo');
 const extra=node(controls,'button','beatForward','›');
 extra.setAttribute('aria-label','下一条');
 const note=node(panel,'div','beatNote',page.sameSession?'同一会话 · 节选':'不同会话 · 按时间排列');
 let pointer=0,timer=null,played=false,range=null;
 function delay(ms){
   if(ms===0)return '同一时刻';
   if(ms<1000)return '不到一秒后';
   const s=Math.round(ms/1000);
   if(s<60)return '约 '+s+' 秒后';
   if(s<3600)return '约 '+Math.round(s/60)+' 分钟后';
   if(s<86400)return '约 '+(s/3600).toFixed(1)+' 小时后';
   return '约 '+(s/86400).toFixed(1)+' 天后';
 }
 function update(){
   main.textContent=timer!==null?'Ⅱ 暂停':pointer===final?'↻ 再看一次':
     mode==='compare'?'看后来':mode==='timeline'?'▶ 播放':mode==='relay'?'传到下一站 →':
     mode==='repeat'?(pointer?'一共说了几次？':'看第一次回复'):'揭开下一句 ↵';
   previous.disabled=!pointer;extra.disabled=pointer===final;
 }
 function pause(){clearTimeout(timer);timer=null;update()}
 function paint(i){
   pointer=i;
   const r=refs[i];
   screen.replaceChildren();
   const meta=node(screen,'div','beatMeta');
   node(meta,'b','',r.who+' · '+r.source);
   node(meta,'time','',r.stamp.slice(0,11));
   if(i>0&&mode!=='compare')node(screen,'div','beatStamp',delay(page.elapsedMs[i]-page.elapsedMs[i-1]));
   if(mode==='repeat'&&i===final){
      node(screen,'strong','beatCount',num(page.count)+' 段');
      note.textContent='同一轮中含该短语的回复段数 · 每段计一次';
   }else note.textContent=page.sameSession?'同一会话 · 节选':'不同会话 · 按时间排列';
   const body=node(screen,'div','beatQuote',r.quote);
   body.classList.toggle('brief',Array.from(r.quote).length<12);
   indicator.textContent=pad(i+1)+' / '+pad(refs.length);
   ticks.forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)));
   if(range){range.value=String(i);range.setAttribute('aria-valuetext',i?'后来':'起初')}
   if(!reduced&&sec.classList.contains('on')){
     screen.animate([{opacity:.76,transform:'translateX('+(mode==='relay'?20:6)+'px)'},{opacity:1,transform:'none'}],{duration:260});
   }
   update();
   if(sec.classList.contains('on'))fit();
 }
 function schedule(){
   timer=setTimeout(()=>{
     if(!sec.classList.contains('on')){pause();return}
     if(blocked()||document.hidden){schedule();return}
     paint(pointer+1);
     if(pointer<final)schedule();else pause()
   },Math.max(2400,Array.from(refs[pointer].quote).length*100));
   update()
 }
 if(mode==='compare'){
   range=node(panel,'input','beatRange');
   range.type='range';range.min='0';range.max='1';range.step='1';
   range.setAttribute('aria-label','拖动对照起初和后来');
   range.oninput=()=>paint(Number(range.value));
   range.onkeydown=e=>e.stopPropagation();
   panel.insertBefore(range,path);
   ticks[0].lastChild.textContent='起初';ticks[1].lastChild.textContent='后来';
 }
 previous.onclick=()=>{pause();paint(Math.max(0,pointer-1))};
 extra.onclick=()=>{pause();paint(Math.min(final,pointer+1))};
 main.onclick=()=>{
   if(timer!==null){pause();return}
   if(pointer===final)paint(0);
   else if(mode!=='timeline')paint(pointer+1);
   if(mode==='timeline')schedule();
 };
 tracks.set(sec,{enter(){if(!played){played=true;paint(0);if(mode==='timeline'&&!reduced)schedule()}},leave:pause,reset(){pause();played=false}});
 paint(0)
}
