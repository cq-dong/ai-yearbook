(() => {
  const SVG_NS = 'http://www.w3.org/2000/svg';
  const FACES = new Set(['happy', 'wink', 'sleep', 'shock', 'focus', 'sing']);
  let instanceSeq = 0;

  function el(tag, attrs, parent) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (const [key, val] of Object.entries(attrs)) {
        if (val !== undefined && val !== null) {
          node.setAttribute(key, String(val));
        }
      }
    }
    if (parent) {
      parent.appendChild(node);
    }
    return node;
  }

  function addGradient(defs, type, id, attrs, stops) {
    const grad = el(type, { id, ...attrs }, defs);
    for (const [offset, color, opacity] of stops) {
      el(
        'stop',
        {
          offset,
          'stop-color': color,
          ...(opacity !== undefined ? { 'stop-opacity': opacity } : null),
        },
        grad
      );
    }
    return `url(#${id})`;
  }

  function buildFace(layer, faceName, ledFill, ledSoft, blinkClass) {
    const eyes = el('g', { class: blinkClass ? `buddy-eyes ${blinkClass}` : 'buddy-eyes' }, layer);
    const mouth = el('g', { class: 'buddy-mouth' }, layer);
    const extras = el('g', { class: 'buddy-extras' }, layer);

    if (faceName === 'happy') {
      el('rect', { x: 46.5, y: 44.5, width: 10, height: 15.5, rx: 5, fill: ledFill }, eyes);
      el('rect', { x: 79.5, y: 44.5, width: 10, height: 15.5, rx: 5, fill: ledFill }, eyes);
      el('circle', { cx: 49.8, cy: 48.6, r: 2.1, fill: '#f2fffd' }, eyes);
      el('circle', { cx: 82.8, cy: 48.6, r: 2.1, fill: '#f2fffd' }, eyes);
      el(
        'path',
        {
          d: 'M61.5 60.5 Q68 67.2 74.5 60.5',
          fill: 'none',
          stroke: ledFill,
          'stroke-width': 3.4,
          'stroke-linecap': 'round',
        },
        mouth
      );
      return;
    }

    if (faceName === 'wink') {
      el('rect', { x: 46.5, y: 44.5, width: 10, height: 15.5, rx: 5, fill: ledFill }, eyes);
      el('circle', { cx: 49.8, cy: 48.6, r: 2.1, fill: '#f2fffd' }, eyes);
      el(
        'path',
        {
          d: 'M78 52.8 Q84.5 47 91 52.8',
          fill: 'none',
          stroke: ledFill,
          'stroke-width': 3.7,
          'stroke-linecap': 'round',
        },
        eyes
      );
      el(
        'path',
        {
          d: 'M60.8 60.2 Q67.6 66.8 75.2 59.4',
          fill: 'none',
          stroke: ledFill,
          'stroke-width': 3.4,
          'stroke-linecap': 'round',
        },
        mouth
      );
      el(
        'path',
        {
          d: 'M97 39.5 L98.4 42.3 L101.2 43.7 L98.4 45.1 L97 47.9 L95.6 45.1 L92.8 43.7 L95.6 42.3 Z',
          fill: '#ffe59c',
          class: 'buddy-spark',
        },
        extras
      );
      return;
    }

    if (faceName === 'sleep') {
      el(
        'path',
        {
          d: 'M45 53.5 Q51.5 58.6 58 53.5',
          fill: 'none',
          stroke: ledFill,
          'stroke-width': 3.5,
          'stroke-linecap': 'round',
        },
        eyes
      );
      el(
        'path',
        {
          d: 'M78 53.5 Q84.5 58.6 91 53.5',
          fill: 'none',
          stroke: ledFill,
          'stroke-width': 3.5,
          'stroke-linecap': 'round',
        },
        eyes
      );
      el(
        'ellipse',
        {
          cx: 68,
          cy: 63.4,
          rx: 4.1,
          ry: 3.1,
          fill: '#081b30',
          stroke: ledFill,
          'stroke-width': 2.6,
        },
        mouth
      );
      const z1 = el(
        'text',
        {
          x: 92,
          y: 46,
          class: 'buddy-z buddy-z1',
          fill: '#c9fff6',
        },
        extras
      );
      z1.textContent = 'z';
      const z2 = el(
        'text',
        {
          x: 101,
          y: 35,
          class: 'buddy-z buddy-z2',
          fill: '#9efcf0',
        },
        extras
      );
      z2.textContent = 'Z';
      return;
    }

    if (faceName === 'shock') {
      el('circle', { cx: 51.5, cy: 51.5, r: 7.1, fill: ledFill }, eyes);
      el('circle', { cx: 84.5, cy: 51.5, r: 7.1, fill: ledFill }, eyes);
      el('circle', { cx: 51.5, cy: 51.5, r: 2.7, fill: '#0b1c36' }, eyes);
      el('circle', { cx: 84.5, cy: 51.5, r: 2.7, fill: '#0b1c36' }, eyes);
      el('circle', { cx: 49.4, cy: 49.1, r: 1.5, fill: '#ffffff' }, eyes);
      el('circle', { cx: 82.4, cy: 49.1, r: 1.5, fill: '#ffffff' }, eyes);
      el(
        'ellipse',
        {
          cx: 68,
          cy: 64.5,
          rx: 4.5,
          ry: 5.6,
          fill: '#081b30',
          stroke: ledFill,
          'stroke-width': 3,
        },
        mouth
      );
      el(
        'path',
        {
          d: 'M98.5 39.2 L96.3 46.8 M95.5 50.6 L95.5 50.8',
          fill: 'none',
          stroke: '#ffbe82',
          'stroke-width': 3.2,
          'stroke-linecap': 'round',
          class: 'buddy-alert',
        },
        extras
      );
      return;
    }

    if (faceName === 'focus') {
      el(
        'path',
        {
          d: 'M44.5 43.2 L58 46.4 M91.5 43.2 L78 46.4',
          fill: 'none',
          stroke: ledSoft,
          'stroke-width': 3,
          'stroke-linecap': 'round',
        },
        eyes
      );
      el('rect', { x: 45.5, y: 48.2, width: 12.2, height: 10.6, rx: 4.5, fill: ledFill }, eyes);
      el('rect', { x: 78.3, y: 48.2, width: 12.2, height: 10.6, rx: 4.5, fill: ledFill }, eyes);
      el('rect', { x: 48.4, y: 50.5, width: 3.4, height: 3.2, rx: 1.4, fill: '#f2fffd' }, eyes);
      el('rect', { x: 81.2, y: 50.5, width: 3.4, height: 3.2, rx: 1.4, fill: '#f2fffd' }, eyes);
      el(
        'path',
        {
          d: 'M62.5 63.6 L73.5 63.6',
          fill: 'none',
          stroke: ledFill,
          'stroke-width': 3.3,
          'stroke-linecap': 'round',
        },
        mouth
      );
      return;
    }

    el(
      'path',
      {
        d: 'M44.8 53 Q51.3 45.5 57.8 53',
        fill: 'none',
        stroke: ledFill,
        'stroke-width': 3.8,
        'stroke-linecap': 'round',
      },
      eyes
    );
    el(
      'path',
      {
        d: 'M78.2 53 Q84.7 45.5 91.2 53',
        fill: 'none',
        stroke: ledFill,
        'stroke-width': 3.8,
        'stroke-linecap': 'round',
      },
      eyes
    );
    el(
      'path',
      {
        d: 'M61 59.5 Q68 60.5 75 59.5 Q75 68.5 68 68.5 Q61 68.5 61 59.5 Z',
        fill: ledFill,
      },
      mouth
    );
    el(
      'path',
      {
        d: 'M64.2 64.8 Q68 67.2 71.8 64.8',
        fill: 'none',
        stroke: '#ff9c87',
        'stroke-width': 2.3,
        'stroke-linecap': 'round',
      },
      mouth
    );
    el(
      'path',
      {
        d: 'M98.5 47.5 V37.2 L106.5 34.8 V44.5',
        fill: 'none',
        stroke: '#ffe399',
        'stroke-width': 2.5,
        'stroke-linecap': 'round',
        'stroke-linejoin': 'round',
        class: 'buddy-note',
      },
      extras
    );
    el('ellipse', { cx: 96.3, cy: 48, rx: 3.1, ry: 2.3, fill: '#ffe399', class: 'buddy-note' }, extras);
    el('ellipse', { cx: 104.3, cy: 45.2, rx: 3.1, ry: 2.3, fill: '#ffe399', class: 'buddy-note' }, extras);
  }

  function buddy(face) {
    const faceName = FACES.has(face) ? face : 'happy';
    const uid = `bdy-${++instanceSeq}`;
    const line = '#182b52';

    const svg = el('svg', {
      class: `buddy buddy-${faceName}`,
      viewBox: '0 0 136 116',
      role: 'img',
      'aria-label': `AI 小电脑搭子：${faceName}`,
      'data-face': faceName,
    });

    const defs = el('defs', null, svg);
    const shellGrad = addGradient(
      defs,
      'linearGradient',
      `${uid}-shell`,
      { x1: '0.18', y1: '0.04', x2: '0.84', y2: '1' },
      [
        ['0%', '#fffdf8'],
        ['52%', '#f7efe1'],
        ['84%', '#e6d7c3'],
        ['100%', '#d7c3ad'],
      ]
    );
    const shellDepthGrad = addGradient(
      defs,
      'linearGradient',
      `${uid}-depth`,
      { x1: '0', y1: '0', x2: '0', y2: '1' },
      [
        ['0%', '#e8dac6'],
        ['100%', '#cab69f'],
      ]
    );
    const earGrad = addGradient(
      defs,
      'linearGradient',
      `${uid}-ear`,
      { x1: '0.2', y1: '0', x2: '0.8', y2: '1' },
      [
        ['0%', '#fffaf0'],
        ['100%', '#e6d5bf'],
      ]
    );
    const orangeGrad = addGradient(
      defs,
      'linearGradient',
      `${uid}-orange`,
      { x1: '0.15', y1: '0.05', x2: '0.85', y2: '0.95' },
      [
        ['0%', '#ffb76d'],
        ['48%', '#ff8c42'],
        ['100%', '#de6128'],
      ]
    );
    const bandGrad = addGradient(
      defs,
      'linearGradient',
      `${uid}-band`,
      { x1: '0', y1: '0', x2: '0', y2: '1' },
      [
        ['0%', '#ffbe79'],
        ['55%', '#f9853b'],
        ['100%', '#cf5622'],
      ]
    );
    const screenGrad = addGradient(
      defs,
      'radialGradient',
      `${uid}-scr`,
      { cx: '0.46', cy: '0.32', r: '0.78' },
      [
        ['0%', '#1b3564'],
        ['46%', '#112244'],
        ['82%', '#0b1630'],
        ['100%', '#071024'],
      ]
    );
    const screenGloss = addGradient(
      defs,
      'linearGradient',
      `${uid}-gloss`,
      { x1: '0', y1: '0', x2: '0.25', y2: '1' },
      [
        ['0%', '#ffffff', 0.34],
        ['55%', '#a8dcff', 0.08],
        ['100%', '#ffffff', 0],
      ]
    );
    const ledGrad = addGradient(
      defs,
      'linearGradient',
      `${uid}-led`,
      { x1: '0', y1: '0', x2: '0', y2: '1' },
      [
        ['0%', '#b5fff4'],
        ['52%', '#6cf7e2'],
        ['100%', '#35d7c4'],
      ]
    );

    const screenClip = el('clipPath', { id: `${uid}-clip` }, defs);
    el('path', {
      d: 'M36 33 Q68 28.5 100 33 Q106.5 34.2 106.5 41 L106.5 67 Q106.5 74.2 100 75.5 Q68 80 36 75.5 Q29.5 74.2 29.5 67 L29.5 41 Q29.5 34.2 36 33 Z',
    }, screenClip);

    // Ground shadow
    el('ellipse', { cx: 68, cy: 108.5, rx: 40, ry: 5.5, fill: '#0b1735', opacity: 0.24 }, svg);

    const rig = el('g', { class: 'buddy-rig' }, svg);

    // Headphone headband arching behind ears and shell
    el(
      'path',
      {
        d: 'M18 58 C18 22 39 8.5 68 8.5 C97 8.5 118 22 118 58',
        fill: 'none',
        stroke: line,
        'stroke-width': 13.5,
        'stroke-linecap': 'round',
      },
      rig
    );
    el(
      'path',
      {
        d: 'M18 58 C18 22 39 8.5 68 8.5 C97 8.5 118 22 118 58',
        fill: 'none',
        stroke: bandGrad,
        'stroke-width': 8.2,
        'stroke-linecap': 'round',
      },
      rig
    );
    el(
      'path',
      {
        d: 'M36 16.5 Q68 7.5 100 16.5',
        fill: 'none',
        stroke: '#ffe3bd',
        'stroke-width': 2.2,
        'stroke-linecap': 'round',
        opacity: 0.78,
      },
      rig
    );

    // Cat ears
    const ears = el('g', { class: 'buddy-ears' }, rig);
    el(
      'path',
      {
        d: 'M32 30 L27 11.5 Q26.4 8.2 30.2 9.4 L48.5 18.8 Z',
        fill: earGrad,
        stroke: line,
        'stroke-width': 3.2,
        'stroke-linejoin': 'round',
      },
      ears
    );
    el('path', { d: 'M34.2 24.8 L31.7 14.8 L42.5 20.2 Z', fill: '#ffb7a3' }, ears);

    el(
      'path',
      {
        d: 'M104 30 L109 11.5 Q109.6 8.2 105.8 9.4 L87.5 18.8 Z',
        fill: earGrad,
        stroke: line,
        'stroke-width': 3.2,
        'stroke-linejoin': 'round',
      },
      ears
    );
    el('path', { d: 'M101.8 24.8 L104.3 14.8 L93.5 20.2 Z', fill: '#ffb7a3' }, ears);

    // Minimalist base stand / chin
    el(
      'path',
      {
        d: 'M34 90 L102 90 L106 101.5 Q107 105.5 102 105.5 L34 105.5 Q29 105.5 30 101.5 Z',
        fill: shellDepthGrad,
        stroke: line,
        'stroke-width': 3.2,
        'stroke-linejoin': 'round',
      },
      rig
    );
    el('rect', { x: 40, y: 97, width: 22, height: 3.4, rx: 1.7, fill: '#9f8b77' }, rig);
    el('circle', { cx: 93, cy: 98.7, r: 2.4, fill: faceName === 'sleep' ? '#7b93b8' : '#58ecd6' }, rig);

    // Main CRT body (warm cream, slight 3D depth)
    el(
      'rect',
      {
        x: 20,
        y: 21,
        width: 96,
        height: 75,
        rx: 21,
        fill: shellGrad,
        stroke: line,
        'stroke-width': 3.3,
      },
      rig
    );
    // Subtle top rim highlight & bottom inner shade for crisp 3D volume
    el(
      'path',
      {
        d: 'M36 25.2 H100',
        fill: 'none',
        stroke: '#ffffff',
        'stroke-width': 3.2,
        'stroke-linecap': 'round',
        opacity: 0.85,
      },
      rig
    );
    el(
      'path',
      {
        d: 'M24.5 79 Q24.5 92 40 92 H96 Q111.5 92 111.5 79',
        fill: 'none',
        stroke: '#c6b199',
        'stroke-width': 4,
        'stroke-linecap': 'round',
        opacity: 0.55,
      },
      rig
    );

    // Orange over-ear headphone cups (left & right)
    const cups = el('g', { class: 'buddy-cups' }, rig);
    // Left cushion + orange shell
    el('rect', { x: 14.5, y: 43, width: 8.5, height: 30, rx: 4.2, fill: '#2a3d68', stroke: line, 'stroke-width': 2.6 }, cups);
    el('rect', { x: 6, y: 40, width: 13.5, height: 36, rx: 6.7, fill: orangeGrad, stroke: line, 'stroke-width': 3 }, cups);
    el('path', { d: 'M10.2 46.5 V57', fill: 'none', stroke: '#ffe4be', 'stroke-width': 2.2, 'stroke-linecap': 'round', opacity: 0.82 }, cups);
    // Right cushion + orange shell
    el('rect', { x: 113, y: 43, width: 8.5, height: 30, rx: 4.2, fill: '#2a3d68', stroke: line, 'stroke-width': 2.6 }, cups);
    el('rect', { x: 116.5, y: 40, width: 13.5, height: 36, rx: 6.7, fill: orangeGrad, stroke: line, 'stroke-width': 3 }, cups);
    el('path', { d: 'M121.2 46.5 V57', fill: 'none', stroke: '#ffe4be', 'stroke-width': 2.2, 'stroke-linecap': 'round', opacity: 0.82 }, cups);

    // Recessed bezel + convex CRT screen
    const screenPath =
      'M36 33 Q68 28.5 100 33 Q106.5 34.2 106.5 41 L106.5 67 Q106.5 74.2 100 75.5 Q68 80 36 75.5 Q29.5 74.2 29.5 67 L29.5 41 Q29.5 34.2 36 33 Z';

    el(
      'path',
      {
        d: screenPath,
        fill: screenGrad,
        stroke: line,
        'stroke-width': 3.2,
        'stroke-linejoin': 'round',
      },
      rig
    );

    const screenInner = el('g', { 'clip-path': `url(#${uid}-clip)` }, rig);

    // Convex CRT highlight arc
    el(
      'path',
      {
        d: 'M30 33 Q68 27 106 33 L106 49 Q68 41 30 51 Z',
        fill: screenGloss,
      },
      screenInner
    );
    el(
      'path',
      {
        d: 'M36.5 38.5 Q47 34.8 61 34.5',
        fill: 'none',
        stroke: '#ffffff',
        'stroke-width': 2.4,
        'stroke-linecap': 'round',
        opacity: 0.45,
      },
      screenInner
    );

    // Blush cheeks
    const blushOpacity = faceName === 'shock' ? 0.45 : faceName === 'focus' ? 0.55 : 0.82;
    el('ellipse', { cx: 42.5, cy: 61.5, rx: 6.2, ry: 3.4, fill: '#ff8e96', opacity: blushOpacity }, screenInner);
    el('ellipse', { cx: 93.5, cy: 61.5, rx: 6.2, ry: 3.4, fill: '#ff8e96', opacity: blushOpacity }, screenInner);

    // Subtle LED ambient glow behind eyes
    el('ellipse', { cx: 51.5, cy: 52, rx: 11, ry: 8.5, fill: '#4af5de', opacity: 0.14 }, screenInner);
    el('ellipse', { cx: 84.5, cy: 52, rx: 11, ry: 8.5, fill: '#4af5de', opacity: 0.14 }, screenInner);

    const blinkClass =
      faceName === 'happy' || faceName === 'focus' ? 'buddy-blink' : '';
    buildFace(screenInner, faceName, ledGrad, '#96fff0', blinkClass);

    // Minimalist front chin LED indicator on CRT bezel
    el('rect', { x: 58, y: 84, width: 20, height: 3.2, rx: 1.6, fill: '#d2c0aa' }, rig);
    el(
      'circle',
      {
        cx: 96,
        cy: 85.6,
        r: 2.3,
        fill: faceName === 'sleep' ? '#f6b36b' : '#4cecd8',
        stroke: line,
        'stroke-width': 1.1,
      },
      rig
    );

    return svg;
  }

  window.buddy = buddy;
})();

const $=sel=>document.querySelector(sel), all=sel=>Array.from(document.querySelectorAll(sel));
const D=bookData, pad=n=>String(n).padStart(2,'0'), num=n=>n.toLocaleString('zh-CN'), TAU=Math.PI*2;
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
function node(parent,tag,cls='',value=''){
 const n=document.createElement(tag);n.className=cls;n.textContent=value;parent.append(n);return n;
}
function lines(el,text){
 el.replaceChildren();
 text.split('\n').forEach((str,i)=>{if(i)el.append(document.createElement('br'));el.append(document.createTextNode(str))});
}
function copy(box,page){
 node(box,'div','by',page.by);lines(node(box,'h2'),page.title);lines(node(box,'p'),page.body);
}
$('#teaser').textContent=D.teaser;
$('#scope').textContent=D.scope;
$('#method').textContent=D.method;$('#scopeDetails').textContent=D.scopeDetails;
if(D.sample)$('#edition').textContent=D.year+' 演示回放';
lines($('#outro'),D.outro);
for (const key of ['words','team','clock','streak']){
 if(!D[key])$('#'+key).remove();
 else copy($('#'+key+' .copy'),D[key]);
}
// V7. Keep a stage on a separate origin. Give it only the citations chosen for this scene.
const stages=new Map();
function updateTheme(){
 if(!D.edition)return;
 const {title,color}=D.edition;
 document.body.classList.add('tailored');
 document.body.style.setProperty('--book-hue',color);
 const h=$('#cover h1'),mark=h.querySelector('svg'),lines=title.split('\n');
 h.replaceChildren();
 if(lines.length>1)h.append(document.createTextNode(lines[0]),document.createElement('br'));
 node(h,'span','',lines.at(-1)).append(mark);
 h.style.setProperty('--len',Math.max(5,...lines.map(x=>Array.from(x).length)));
 document.title=title.replace('\n','')+' · '+D.year+' AI 年度回放';
 $('#cover').dataset.label='开场';
}
updateTheme();
const refsDialog=node(document.body,'dialog');refsDialog.id='readOriginal';
function readFromTop(d){
 const title=d.querySelector('h3');
 if(title){title.tabIndex=-1;title.autofocus=true}
 d.showModal();d.scrollTop=0;
}
const frameHead='<!doctype html><html lang=zh-CN><head><meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; base-uri \'none\'; connect-src \'none\'; object-src \'none\'; form-action \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'"><style>*{box-sizing:border-box}body,html{margin:0;width:360px;height:340px;overflow:hidden;color:#fff;font:16px/1.45 \"PingFang SC\",\"Microsoft YaHei\",sans-serif}button,input,select{font:inherit;cursor:pointer}body{touch-action:pan-x pinch-zoom}button:focus-visible,input:focus-visible{outline:3px solid currentColor;outline-offset:2px}@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}</style></head><body>';
function frameBoot(){
 let failed=false;
 const status=()=>parent.postMessage({replay:'ready',controls:document.querySelectorAll('button,input,select,details,[role=button],[role=slider]').length,failed},'*');
 window.addEventListener('error',()=>{failed=true;status()});
 window.addEventListener('unhandledrejection',()=>{failed=true;status()});
 window.addEventListener('load',()=>setTimeout(status,40),{once:true});
 const special=t=>t.closest('button,input,select,[role=slider],[role=button],[data-drag],details');
 // Chrome can lose the synthesized click when a touch lands in a scaled sandbox.
 // Cancel only a plain button tap. Native sliders, accessibility clicks and author drags stay native.
 let tap=null;
 window.addEventListener('touchstart',e=>{
   const btn=e.target.closest?.('button:not(:disabled)');
   const t=e.touches[0];
   tap=btn&&!btn.closest('[data-drag]')&&e.touches.length===1?{btn,x:t.clientX,y:t.clientY,id:t.identifier}:null;
 },{passive:true});
 const moved=t=>!t||t.identifier!==tap.id||Math.hypot(t.clientX-tap.x,t.clientY-tap.y)>10;
 window.addEventListener('touchmove',e=>{if(tap&&moved(e.touches[0]))tap=null},{passive:true});
 window.addEventListener('touchcancel',()=>tap=null);
 window.addEventListener('touchend',e=>{
   if(!tap)return;
   const btn=tap.btn,ok=!moved(e.changedTouches[0]);tap=null;
   if(!ok||e.defaultPrevented||!e.cancelable||!btn.isConnected||!btn.getClientRects().length||btn.disabled)return;
   e.preventDefault();
   btn.click();
 },{passive:false});
 const tell=dir=>parent.postMessage({replay:'page',dir},'*');
 let start=null;
 window.addEventListener('pointerdown',e=>{start=special(e.target)||!e.isPrimary?null:[e.clientX,e.clientY]});
 window.addEventListener('pointercancel',()=>start=null);
 window.addEventListener('pointerup',e=>{
   let t=start;start=null;if(!t)return;
   let y=t[1]-e.clientY;
   if(Math.abs(y)>38&&Math.abs(y)>Math.abs(t[0]-e.clientX)*1.3)tell(Math.sign(y));
 });
 window.addEventListener('keydown',e=>{
  if(!['PageDown','PageUp','ArrowDown','ArrowUp'].includes(e.key)||special(e.target)||e.repeat)return;
  tell(['PageDown','ArrowDown'].includes(e.key)?1:-1)
 });
 let last=0;
 window.addEventListener('wheel',e=>{
  if(!e.ctrlKey&&!special(e.target)&&Math.abs(e.deltaY)>20&&Date.now()-last>600){last=Date.now();tell(Math.sign(e.deltaY))}
 },{passive:true})
}
function createStage(page,scene,right){
 page.classList.add('theater');
 const housing=node(right,'div','playhouse');
 const tools=node(right,'div','stageTools');
 const reset=node(tools,'button','','↻　重新体验');
 const show=node(tools,'button','','看原话　'+scene.rows.length+' 条');
 node(page.querySelector('.copy'),'div','direction',scene.hint);
 const proof=scene.rows.map(({quote,stamp,source,gap})=>({quote,stamp,source,gap}));
 const safe=JSON.stringify(proof).replaceAll('<','\\u003c').replaceAll('>','\\u003e').replaceAll('&','\\u0026');
 const doc=frameHead+'<script>window.cuts='+safe+';('+frameBoot.toString()+')();<\/script>'+scene.markup+'</body></html>';
 let frame=null;
 function resize(){
  if(frame)frame.style.transform='scale('+housing.clientWidth/360+')';
 }
 function leave(){if(frame){frame.remove();frame=null}}
 function enter(){
   leave();
   frame=document.createElement('iframe');
   frame.setAttribute('sandbox','allow-scripts');frame.title=scene.by;
   frame.setAttribute('referrerpolicy','no-referrer');
   frame.srcdoc=doc;housing.append(frame);resize()
 }
 show.onclick=()=>{
  const d=refsDialog;d.replaceChildren();node(d,'h3','',scene.by);
  for(const r of proof){
   const item=node(d,'div','citation');
   node(item,'time','',r.stamp+' · '+r.source);
   node(item,'div','',r.quote);
  }
  const caption={relay:'不同客户端，同一项目。交接依据见原话。',session:'这些话来自同一会话。',sequence:'按时间排列。相邻的消息未必在讨论同一任务。'};
  node(d,'p','',caption[scene.relation]);
  node(d,'button','','回到这一幕').onclick=()=>d.close();
  readFromTop(d)
 };
 reset.onclick=enter;
 stages.set(page,{enter,leave,resize,get frame(){return frame}});
}
window.addEventListener('message',e=>{
 if(e.source&&e.data?.replay==='ready'){
  const f=stages.get(pages[index])?.frame;
  if(!f||f.contentWindow!==e.source||!Number.isInteger(e.data.controls))return;
  f.dataset.controls=String(e.data.controls);f.dataset.failed=String(!!e.data.failed);
  if(e.data.failed)toast('此幕运行异常，可点看原话');
  return
 }
 if(!e.source||e.data?.replay!=='page'||(e.data.dir!==1&&e.data.dir!==-1))return;
 if(e.source===stages.get(pages[index])?.frame?.contentWindow&&!blocked()&&performance.now()-lastGo>580)go(index+e.data.dir);
});
function showMatched(){
 const audit=D.comparison;
 if(!D.voice||!audit)return;
 const target=$('#voice .compare .tiny');
 const button=node(target,'button','matchButton',audit.matched?'按客户端复核  ›':'仅作样本对照  ›');
 button.onclick=()=>{
  const d=refsDialog;d.replaceChildren();
  node(d,'h3','','换一个工具，口气也会变吗？');
  node(d,'p','',audit.matched?'两期各有至少 20 条的客户端，可以在同一来源内复核。词表只识别说法，任务不同也会影响比例。':'没有客户端在两期都达到 20 条。先看两段原话，不能仅据此判断长期习惯变化。');
  for(const c of audit.clients){
   const [a,b]=c.periods;
   const item=node(d,'div','citation');node(item,'b','',c.source);
   node(item,'div','',a.n+' 条 → '+b.n+' 条'+(c.comparable?'':'　·　不足以对比'));
   if(!c.comparable)continue;
   node(item,'div','','字数中位数　'+a.median+' → '+b.median);
   for(const k in a.tones)if(a.tones[k]||b.tones[k]){
    const fmt=p=>(p.tones[k]*100/p.n).toFixed(1)+'%';
    node(item,'div','',k+'　'+fmt(a)+' → '+fmt(b));
   }
   if(c.reversals.length)node(item,'div','warn','与全体方向不同　'+c.reversals.map(x=>x==='median'?'字数':x).join('、'));
  }
  node(d,'button','','返回对照').onclick=()=>d.close();readFromTop(d);
 };
}

for (const scene of D.scenes){
 const sec=node($('#stories'),'section','story');sec.dataset.label=scene.by;
 const w=node(sec,'div','wrap'),left=node(w,'div','copy'),right=node(w,'div','scene');
 copy(left,scene);
 if(scene.style==='stage'){createStage(sec,scene,right);continue}
 const night=scene.rows.every(r=>{const h=+r.time.slice(6,8);return h<6||h>=22});
 const chat=scene.style==='chat';
 sec.classList.add(chat?'windows':night?'dream':'notes');
 if(night&&!chat){
   const moon=node(left,'img','moon');moon.src=$('#sleeper').src;moon.alt='';
   left.prepend(moon);
 }
 const group=node(right,'div',chat?'log':'letters');
 for(const row of scene.rows){
  const block=node(group,'div',chat?'bubble':'letter');
  const day=row.time.split('　');
  const title=node(block,'time');
  if(chat)node(title,'span','window','会话 '+pad(row.window||1));
  node(title,'span','',day[0]);node(title,'span','',day.slice(1).join(' '));
  node(block,chat?'b':'div','',row.quote);
  if(chat&&row.delay)node(block,'small','elapsed','约 '+row.delay+' 秒后');
  if(!chat)node(block,'i','tape');

 }
 if(chat)node(right,'button','again','↻  重播现场').onclick=()=>{
   group.style.display='none';void group.offsetWidth;group.style.display='';
 };
}
if(D.words){
 const keys=D.keys,box=$('#caps');
 keys.forEach(([what,count,days,comment],i)=>{
  const btn=node(box,'button','cap'+(i===0?' big hi':''),what);
  node(btn,'span','','× '+num(count));
  btn.onclick=()=>{
   all('.cap').forEach(b=>{b.classList.toggle('hi',b===btn);b.setAttribute('aria-pressed',String(b===btn))});
   $('#reply').textContent=comment||('在 '+days+' 天的记录里，你都说过「'+what+'」。');
   if(!reduced)btn.animate([{translate:'0 0'},{translate:'0 7px',offset:.32},{translate:'0 -2px',offset:.72},{translate:'0 0'}],{duration:360});
   $('#keyFace').replaceChildren(buddy(['wink','shock','sing','focus','happy'][i%5]));
   fit();
  }
 });
 const base=$('#words .panel');
 const response=node(base,'div','replyLine');
 const face=node(response,'span');face.id='keyFace';face.append(buddy('happy'));
 response.append($('#reply'));
 $('#reply').textContent=keys[0][3]||'点点键帽，听听你常说的那句话。';
 if(keys.length===1)box.classList.add('single');
 if(keys[0][0].length>4)box.classList.add('long');
 for(const b of all('.cap'))b.setAttribute('aria-pressed',b.classList.contains('hi')?'true':'false');

}
const tracks=new Map();
function slider(el,values,locate,draw,selected,stepMs){
 const section=el.closest('section'),play=section.querySelector('.run');
 let dragging=false, at=-1, begun=false, timer=null, done=false;
 function stop(){
  clearTimeout(timer);timer=null;
  play.textContent=done?'↻  重播':'▷  继续播放';
  play.setAttribute('aria-pressed','false');
 }
 function move(i,auto=false){
  i=Math.max(0,Math.min(values.length-1,i));
  done=i===values.length-1;
  if(!auto)stop();
  if(at===i)return;
  at=i;
  el.setAttribute('aria-valuenow',i);el.setAttribute('aria-valuetext',draw(i,values[i]));
 }
 function schedule(ms){
  play.textContent='Ⅱ  暂停';
  play.setAttribute('aria-pressed','true');
  timer=setTimeout(()=>{
   if(!section.classList.contains('on')){stop();return}
   if(document.hidden||document.querySelector('dialog[open]')){schedule(250);return}
   move(at+1,true);
   if(done)stop();else schedule(stepMs);
  },ms);
 }
 function start(){
  begun=true;
  if(reduced||values.length<2){move(selected);done=true;stop();return}
  move(0,true);
  schedule(Math.max(1050,stepMs));
 }
 play.hidden=values.length<2;
 play.onclick=()=>{
  if(timer!==null){stop();return}
  if(done)move(0,true);
  schedule(stepMs);
 };
 tracks.set(section,{enter(){if(!begun)start()},leave(){stop()},reset(){stop();begun=false}});
 el.setAttribute('aria-valuemin','0');el.setAttribute('aria-valuemax',values.length-1);
 function point(e){
  const r=el.getBoundingClientRect(),x=(e.clientX-r.x)/r.width,y=(e.clientY-r.y)/r.height;
  const i=locate(x,y);if(i!=null)move(i);
 }
 el.onpointerdown=e=>{if(el.id==='dial'){const r=el.getBoundingClientRect();if(Math.hypot(e.clientX-r.left-r.width/2,e.clientY-r.top-r.height/2)<r.width*.19)return}dragging=true;el.setPointerCapture(e.pointerId);point(e)};
 el.onpointermove=e=>{if(dragging||e.pointerType==='mouse'&&performance.now()-lastGo>600)point(e)};
 el.onlostpointercapture=()=>dragging=false;
 el.onkeydown=e=>{
  if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){
   e.stopPropagation();e.preventDefault();
   move(e.key==='Home'?0:e.key==='End'?values.length-1:at+(e.key==='ArrowRight'?1:-1));
  }
 };
 move(selected);
 if(reduced){done=true;stop()}
}
function cloud(id,items,n){
 const root=$(id);root.replaceChildren();
 if(!items.length){node(root,'span','emptyCloud',n?'这段话里没有匹配的关键词':'这段时间，信号静悄悄。');return}
 const order=[0,3,1,4,2,5,6];
 items.forEach(([word,hits],i)=>{
  const c=node(root,'span','tag t'+order[i]);
  node(c,'b','',word);node(c,'sup','',hits);
  if(word.length>4)c.classList.add('longWord');
  c.title='有 '+num(hits)+' 条消息提到「'+word+'」';
  c.style.setProperty('--weight',Math.sqrt(hits/items[0][1]).toFixed(3));
 });
}
const pulse=$('#pulse'), days=D.days;
const dayMax=Math.max(...days.map(x=>x[1])), peak=days.findIndex(x=>x[1]===dayMax);
pulse.style.gap=Math.min(4,100/days.length)+'px';
const bars=days.map(([d,val])=>{
 const line=node(pulse,'i');line.style.height=Math.max(4,100*val/dayMax)+'%';
 if(days.length<18)line.style.maxWidth='18px';return line;
});
pulse.style.justifyContent='space-around';
const ends=all('.readout span');ends[0].textContent=days[0][0];ends[1].textContent=days.length>1?days.at(-1)[0]:'';
const waveNote=$('#waveNote');
waveNote.textContent=days.length===1?'唯一有记录的一天':(days.length<D.active?'最长连续记录':'有消息的日子')+' · '+days.length+' 天';
const scanLine=node(pulse,'span','scanline');
slider(pulse,days,x=>Math.floor(x*days.length),(i,[d,n])=>{
 bars.forEach((bar,j)=>{bar.classList.toggle('hi',i===j);bar.classList.toggle('played',j<i)});
 scanLine.style.left=((i+.5)*100/days.length)+'%';
 $('#peak').textContent=d+'　'+num(n)+' 条';
 cloud('#dayCloud',D.clouds.days[i],n);return d+' '+n+' 条';
},peak,Math.min(1100,Math.max(180,30000/days.length)));
function ratio(n,total){
 const v=n*100/total;
 if(v>0&&v<.1)return '<0.1%';
 return Number(v.toFixed(1))+'%';
}
const rank=$('#ranking'),detail=$('#client'),limit=6;
const leader=D.clients[0],tie=D.clients.filter(c=>c[1]===leader[1]).length;
if(tie===1){
 const hero=$('#team h2');
 hero.textContent=D.clients.length===1?'陪你聊天的': '最常被你叫醒的';
 node(hero,'span','leadName',leader[0]);
}
const colors=['#333dc2','#b6450c','#22645b','#3d4998','#923b5c','#255981'];
function rankGroup(start){
 rank.replaceChildren();
 D.clients.slice(start,start+limit).forEach(([name,n,ns,nd],j)=>{
  const b=node(rank,'button','rankRow');
  node(b,'small','place',pad(1+D.clients.findIndex(c=>c[1]===n)));
  node(b,'span','rankLabel',name);node(b,'b','rankN',num(n)+' 条');
  node(b,'span','rankPercent',ratio(n,D.total));
  const rail=node(b,'span','rail'),fill=node(rail,'i');
  b.style.setProperty('--ink',colors[j]);fill.style.width=(100*n/D.total)+'%';
  b.onclick=()=>{
   all('.rankRow').forEach(r=>r.setAttribute('aria-pressed',r===b?'true':'false'));
   detail.textContent=name+'　'+num(nd)+' 天 · '+num(ns)+' 个会话';
  };
  if(j===0)b.click();
 });
}
rankGroup(0);
if(D.clients.length>limit){
 let from=0;const nextGroup=node($('#rankTools'),'button','tiny','下一组 ↻');
 nextGroup.onclick=()=>{from=from+limit>=D.clients.length?0:from+limit;rankGroup(from);fit()};
}
const tokenRows=Object.entries(D.tokens||{}).sort((a,b)=>b[1].total-a[1].total);
if(tokenRows.length){
 const shown=tokenRows.reduce((s,[,r])=>s+r.total,0),meter=$('#meter');
 const label=node($('#rankTools'),'button','usageBtn',(shown>=1e8?'约 '+(shown/1e8).toFixed(2)+' 亿':num(shown))+' tokens　›');
 label.onclick=()=>readFromTop(meter);
 $('#tokenTotal').textContent=num(shown)+' tokens';
 $('#tokenScope').textContent='共 '+num(tokenRows.reduce((s,[,r])=>s+r.sessions,0))+' / '+num(D.clients.reduce((s,r)=>s+r[2],0))+' 个会话有可核对的用量。';
 for(const [name,r] of tokenRows){
  const box=node($('#tokenList'),'div','meterItem');
  const header=node(box,'div','pair');node(header,'b','',name);node(header,'b','',num(r.total));
  node(box,'div','tiny',r.sessions+' / '+D.clients.find(a=>a[0]===name)[2]+' 个会话，'+num(r.responses)+' 次有记录的响应');
 }
 $('#closeMeter').onclick=()=>meter.close();
 $('#usageLabel').textContent='有记录的用量 · '+tokenRows.length+' 个来源';
}else $('#usageLabel').remove();
const hours=D.hours, high=Math.max(...hours),dial=$('#dial'),svg=$('#dial svg');
function svgEl(tag,attr,txt=''){
 const el=document.createElementNS('http://www.w3.org/2000/svg',tag);
 Object.entries(attr).forEach(([k,v])=>el.setAttribute(k,v));el.textContent=txt;svg.append(el);return el;
}
for(const r of [119,218])svgEl('circle',{cx:250,cy:250,r,stroke:'#adccff',opacity:.3,fill:'none','stroke-dasharray':r>130?'2 6':'1 3'});
for(let i=0;i<24;i++){
 const a=i*15,end=143+62*hours[i]/high;
 svgEl('line',{x1:250,x2:250,y1:110,y2:250-end,transform:'rotate('+a+' 250 250)',stroke:'#81d5ee','stroke-linecap':'round','stroke-width':16,class:'hand'});
 if(i%3===0)svgEl('text',{x:250+239*Math.sin(a*Math.PI/180),y:256-239*Math.cos(a*Math.PI/180),fill:'#cfddf5','font-size':19,'font-family':'monospace','text-anchor':'middle'},pad(i));
}
const needle=svgEl('g',{id:'needle'});
needle.append(svgEl('path',{d:'M244 137 L250 27 L256 137 Z',fill:'#ffe0a8'}));
needle.append(svgEl('circle',{cx:250,cy:137,r:7,fill:'#fff3c4',stroke:'#ffa16e','stroke-width':3}));
let degree=0;
slider(dial,hours,(x,y)=>Math.hypot(x-.5,y-.5)<.19?null:(Math.round(Math.atan2(x-.5,.5-y)*24/TAU)+24)%24,(i,n)=>{
 all('.hand').forEach((el,j)=>{
  el.setAttribute('stroke',i===j?'#ffad71':(j<6||j>20)?'#b6a1ff':'#78e2f3');
  el.style.opacity=j===i?1:hours[j]===0?.16:.64;
 });
 degree+=((i*15-degree)%360+540)%360-180;
 needle.style.transform='rotate('+degree+'deg)';
 $('#clock').style.setProperty('--glow',i<6||i>=21?'#62339c':i<11?'#ac4f55':i<18?'#276ac0':'#924064');
 $('#hour').textContent=pad(i)+':00';$('#hrCount').textContent=num(n)+' 条';
 cloud('#hourCloud',D.clouds.hours[i],n);
 return i+' 点 '+n+' 条';
},hours.indexOf(high),860);
function newChapter(id,label){
 const page=node($('#stories'),'section','extraChapter');page.id=id;page.dataset.label=label;
 const w=node(page,'div','wrap');
 return [node(w,'div','copy'),node(w,'div','scene')];
}
const compactDay=s=>s.slice(5).replace('-','.');
if(D.projects.length){
 const [left,right]=newChapter('projects','项目足迹');
 const items=D.projects,top=k=>items.reduce((a,b)=>a[k]>=b[k]?a:b);
 const longest=top('span'),talk=top('chars'),active=top('days');
 const many=D.workspaces>1;
 node(left,'div','by','项目足迹 · '+num(D.workspaces)+' 个工作区');
 const heading=node(left,'h2');
 lines(heading,!many?'在这个项目里，\n你留下了什么？':longest===talk?'聊得最久，\n也写得最多': '哪个项目，\n让你最挂心？');
 const wins=node(left,'div','wins');
 for(const [what,p,n] of [['跨度最长',longest,longest.span+' 天'],['输入最多',talk,num(talk.chars)+' 字'],['活跃天数',active,active.days+' 天']]){
  const btn=node(wins,'button','win');node(btn,'small','',what);node(btn,'b','',p.name);node(btn,'em','',n);
  btn.onclick=()=>select(items.indexOf(p));
 }
 const box=node(right,'div','projectCard'),header=node(box,'div','pair');
 node(header,'span','tiny','项目手记');const counter=node(header,'span','tiny');
 const name=node(box,'h3'),description=node(box,'p');
 const strip=node(box,'div','range');const date=node(strip,'span');const span=node(strip,'span');
 const line=node(box,'div','yearLine'),extent=node(line,'span');
 const stats=node(box,'div','stats'),nav=node(box,'div','pair bookNav');
 const prev=node(nav,'button','','‹　上一个'),next=node(nav,'button','','下一个　›');
 let selected=0;
 function select(i){
  selected=(i+items.length)%items.length;const p=items[selected];
  counter.textContent=pad(selected+1)+' / '+pad(items.length);
  name.textContent=p.name;description.textContent=p.summary;
  if(box.closest('section').classList.contains('on'))requestAnimationFrame(fit);
  date.textContent=compactDay(p.start)+' — '+compactDay(p.end);span.textContent='跨度 '+p.span+' 天';
  const year=Date.UTC(D.year+1,0,1)-Date.UTC(D.year,0,1);
  extent.style.left=(Date.parse(p.start)-Date.UTC(D.year,0,1))/year*100+'%';
  extent.style.width=p.span*86400000/year*100+'%';
  stats.replaceChildren();
  for(const [key,n] of [['活跃天数',p.days],['消息条数',p.n],['输入字数',p.chars]]){
   const pair=node(stats,'div');node(pair,'b','',num(n));node(pair,'small','',key);
  }
  if(!reduced&&box.closest('section').classList.contains('on'))box.animate([{opacity:.55},{opacity:1}],{duration:300});
 }
 prev.onclick=()=>select(selected-1);next.onclick=()=>select(selected+1);
 if(items.length===1)nav.remove();
 select(0);
}
if(D.voice){
 const [left,right]=newChapter('voice','你的说话方式');copy(left,D.voice);
 const [a,b]=D.style,box=node(right,'div','compare');
 const head=node(box,'div','period');
 for(const period of [a,b]){
  const column=node(head,'div');
  node(column,'small','',compactDay(period.start)+' — '+compactDay(period.end));
  node(column,'b','',num(period.n)+' 条');
 }
 function compareRow(label,x,y,unit){
  const row=node(box,'div','compareRow');
  const z=unit===' 字'?Math.max(x,y,1):Math.max(1,...['提出疑问','说明限制','要求核验','追问进度','征询建议','交给 AI 决定'].map(k=>Math.max(a.tones[k]*100/a.n,b.tones[k]*100/b.n)));const fmt=v=>unit===' 字'?num(v)+unit:Number(v.toFixed(1))+'%';
  node(row,'b','',fmt(x));node(row,'span','',label);node(row,'b','',fmt(y));
  const track=node(row,'div','duo');
  for(const n of [x,y])node(track,'i').style.width=(48*n/z)+'%';
 }
 compareRow('每条字数中位数',a.median,b.median,' 字');
 const labels=['提出疑问','说明限制','要求核验','追问进度','征询建议','交给 AI 决定'];
 const choices=labels.filter(k=>a.tones[k]+b.tones[k]>0).slice(0,4);
 for(const k of choices)compareRow(k,100*a.tones[k]/a.n,100*b.tones[k]/b.n,'%');
 node(box,'div','tiny','最早与最近各三分之一活跃日 · 语气按关键词近似');
 if(D.voice.quotes){
  const phrases=node(left,'div','phrases');
  D.voice.quotes.forEach(([time,text])=>{
   const r=node(phrases,'div');node(r,'time','',time);node(r,'span','','“'+text+'”');
  });
 }
}
// Decorations derive from selected sources and counts, never raw messages.
$('#mailCount').textContent=num(D.total);
const stars=(host,n)=>{
 const layer=node(host,'div','sky');layer.setAttribute('aria-hidden','true');
 for(let i=0;i<n;i++){
  const s=node(layer,'i');s.style.left=(i*39.47+5.8)%100+'%';s.style.top=(i*i*17.33+5.1)%100+'%';
  s.style.setProperty('--dia',((i%6===1?13:1)+i%4*2)+'px');s.style.animationDelay=(-i*.37)+'s'
 }
}
for(const sec of all('#cover,#clock,.dream,#finish'))stars(sec,50);
for(const sec of all('.notes'))sec.querySelector('.letters').prepend(buddy('focus'));
for(const sec of all('.windows'))sec.querySelector('.log').prepend(buddy('shock'));
const device=node($('#streak .panel'),'div','deck');
node(device,'i');node(device,'span','',D.days.length>1?'对话录音带':'对话记录');node(device,'b','','A  /  '+D.year);
$('#streak .panel').prepend(device);
const visor=node($('#team .copy'),'div','winner');
visor.append(buddy(tie===1?'wink':'happy'));
node(visor,'b','',ratio(leader[1],D.total));
node(visor,'span','','消息占比');
const mini=node($('#team .scene'),'div','slip');
node(mini,'span','','消息分布');node(mini,'b','',num(D.total)+' 条');
$('#team .scene').prepend(mini);
const storeys=all('#projects .win');
storeys.forEach((b,i)=>b.setAttribute('aria-label',b.innerText+'，打开项目手记'));
if(D.projects?.length){
 const b=$('.projectCard');
 const clips=node(b,'div','tabs');
 D.projects.forEach((p,i)=>{
   const tab=node(clips,'i');tab.style.setProperty('--i',i);
 });
}
if(D.voice){
 const headline=$('.compareRow');
 headline.classList.add('median');
 const [a,b]=D.style;
 if(Math.min(a.n,b.n)>19) $('.compare .tiny').textContent='前后各 '+Math.floor(D.active/3)+' 个活跃日 · 语气按关键词近似';
}
// A private callback, separate from the shareable canvas.
const coda=D.encore&&D.keys.length?node($('#outro'),'button','lastKey'):null;
if(coda){
 const end=node($('#outro'),'span','answer');end.setAttribute('aria-live','polite');
 coda.textContent=D.keys[0][0]+'  ↵';
 coda.setAttribute('aria-label','按下年度快捷键「'+D.keys[0][0]+'」');
 coda.onclick=()=>{
   const opened=coda.classList.toggle('answered');
   coda.setAttribute('aria-expanded',String(opened));
   $('#face').replaceChildren(buddy(opened?'wink':'sing'));
   end.replaceChildren();
   if(opened){
     const res=node(end,'span','');
     res.append(buddy('wink'),document.createTextNode(D.encore));
     if(!reduced){
      for(let i=0;i<32;i++){
       const dot=node($('#finish'),'i','confetti');
       const x=coda.getBoundingClientRect();
       dot.style.left=x.x+x.width*.5+'px';dot.style.top=x.top+'px';dot.style.background=['#f6ffc7','#ff9951','#ba9cff','#8fffcf'][i%4];
       const a=i*2.4,d=90+(i%8)*23;
       const flight=dot.animate([{translate:'0 0',opacity:1},{translate:Math.sin(a)*d+'px '+(-125+Math.cos(a)*d)+'px',rotate:(i*73)+'deg',offset:.58},{translate:Math.sin(a)*d*1.3+'px '+(-22+Math.cos(a)*d)+'px',rotate:(i*104)+'deg',opacity:0}],{duration:780+i*13,easing:'ease-out'});
       flight.onfinish=()=>dot.remove();
      }
     }
   }
   fit()
 };
}
for(const el of all('.bubble b'))if([...el.textContent].length>6)el.dataset.long='1';

const audio=$('#bgm'),music=$('#music');
let silent=false,timer;
function toast(text){$('#toast').textContent=text;$('#toast').style.opacity=1;clearTimeout(timer);timer=setTimeout(()=>$('#toast').style.opacity=0,2300)}
function playMusic(explicit=false){
 if(!document.hidden&&!silent&&audio.paused)audio.play().catch(()=>{if(explicit)toast('请点击右上角开启配乐')});
}
function sync(){
 music.classList.toggle('playing',!audio.paused);
 music.title=(audio.paused?'播放配乐':'暂停配乐')+'《再按一次回车》';music.setAttribute('aria-label',music.title);
}
let fadeFrame;
audio.volume=.68;
audio.onplay=()=>{
 sync();
 cancelAnimationFrame(fadeFrame);
 const start=performance.now();
 function fade(now){
  const t=Math.min(1,Math.max(0,(now-start)/420));
  audio.volume=.68*Math.sin(Math.PI*t/2);
  if(t<1)fadeFrame=requestAnimationFrame(fade);
 }
 fade(start);
};
audio.onpause=()=>{cancelAnimationFrame(fadeFrame);sync()};
sync();
music.onclick=()=>{silent=!audio.paused;if(silent)audio.pause();else playMusic(true)};
$('#info').onclick=()=>readFromTop($('#about'));$('#close').onclick=()=>$('#about').close();
all('dialog').forEach(d=>d.addEventListener('click',e=>{if(e.target===d)d.close()}));
// Open with a personal exchange. A short replay can still tell a complete story.
const personal=all('.story');
if(D.edition){
 const placed=new Map();
 D.scenes.forEach((s,i)=>{
   const target=placed.get(s.after)||document.getElementById(s.after);
   target.after(personal[i]);placed.set(s.after,personal[i])
 });
 showMatched()
}else{
 if(personal.length)($('#words')||$('#cover')).after(personal[0]);
 if(personal.length===3)$('#team').after(personal[1]);
 if(D.comparison)showMatched()
}
// Edition C uses the same sections, navigation, sounds, transitions and mascot as the base book.
if(D.annual){
 document.body.classList.add('anthology');
 const registry=new Map(all('section').filter(s=>s.id).map(s=>[s.id,s]));
 personal.forEach((s,i)=>registry.set('scene'+(i+1),s));
 const proof=(page)=>{
  const d=refsDialog;d.replaceChildren();
  node(d,'h3','',page.by);
  if(page.detail)node(d,'p','',page.detail);
  for(const q of page.refs){
   const b=node(d,'div','citation');
   node(b,'time','',q.stamp+' · '+q.source+' · '+q.who);
   node(b,'div','',q.quote)
  }
  node(d,'p','',page.relay?'不同客户端，同一工作区。共同原话「'+page.relay+'」':page.style==='dialog'?'同一会话的节选，中间可能隔着别的发言。助手提到的执行结果来自当时的回复。':'原话节选，按时间排列。对话中的请求、建议与实际结果可能不同。');
  node(d,'button','','回到回放').onclick=()=>d.close();readFromTop(d)
 };
 for(const [pi,page] of D.annual.pages.entries()){
   const mode=page.style,sec=node($('#book'),'section','sheet '+(mode==='letter'?'closing':mode));
   registry.set(page.id,sec);sec.dataset.label=page.by;
   const w=node(sec,'div','wrap'),left=node(w,'div','copy'),right=node(w,'div','scene');
   copy(left,page);
   const stack=node(right,'div','railset');
   const avatar=buddy(({dialog:'shock',pair:'wink',bars:'focus',letter:'sing',strip:'happy'})[mode]);
   stack.append(avatar);
   const stamps=page.refs;
   if(page.action)buildBeat(sec,stack,page);
   else if(mode==='bars'){
     const slip=node(stack,'div','cslip');
     const head=node(slip,'div','cstub');node(head,'b','',D.year+'  /  '+page.by);node(head,'i','','•••');
     const max=Math.max(...page.lines.map(r=>r.value),1);
     for(const r of page.lines){
       const line=node(slip,'div','crow');
       const top=node(line,'div','cbarline');
       node(top,'b','',r.label);const value=node(top,'strong','',Number(r.value).toLocaleString('zh-CN'));node(value,'span','',r.unit);
       node(node(line,'div','cbar'),'i').style.width=r.value>0?Math.max(1.2,100*r.value/max)+'%':'0';
       node(line,'div','cunit',r.detail);
     }
   }else if(mode==='letter'){
     const sheet=node(stack,'div','cletter');
     for(const r of page.lines){
        const paper=node(sheet,'div','cline');node(paper,'b','',r.label);node(paper,'div','',r.detail);
     }
   }else{
     for(const [i,row] of stamps.entries()){
       const b=node(stack,'div','cquote '+(row.side==='U'?'sent':'received'));
       b.style.setProperty('--i',i);
       const date=node(b,'div','cmeta');
       node(date,'b','',row.who+' · '+row.source);
       node(date,'time','',row.stamp.slice(0,11).replace('-','.'));
       node(b,'div','cwords',row.quote);
       if(mode==='strip')node(b,'i','tape')
     }
   }
   const btn=node(right,'button','cproof',mode==='bars'?'查看口径和原话  ›':'看原话  ·  '+stamps.length+' 条  ›');
   btn.onclick=()=>proof(page)
 }
 if(D.journey){
   const route=D.journey, months=route.months;
   const sec=node($('#book'),'section','sheet calendar');
   sec.dataset.label='逐月回看';registry.set('journey',sec);
   const wrap=node(sec,'div','wrap'),left=node(wrap,'div','copy'),right=node(wrap,'div','scene');
   const stamp=node(left,'div','by'),heading=node(left,'h2'),caption=node(left,'p');
   const sheet=node(right,'div','monthBook panel');
   const ribbon=node(sheet,'div','monthRibbon'),date=node(ribbon,'b'),count=node(ribbon,'span');
   ribbon.append(buddy('focus'));
   const rail=node(sheet,'div','monthRail');
   rail.setAttribute('role','group');rail.setAttribute('aria-label','选择月份，柱高代表输入条数');
   const list=node(sheet,'div','monthList');
   const nav=node(sheet,'div','monthNav');
   const back=node(nav,'button','','‹ 上月'),play=node(nav,'button'),next=node(nav,'button','','下月 ›');
   const evidence=node(right,'button','cproof','看当月原话  ›');
   const peak=Math.max(...months.map(m=>m.n),1);
   const first=months.findIndex(m=>m.items.length);
   let at=first,timer=null,begun=false;
   const tabs=months.map((m,i)=>{
     const tab=node(rail,'button');
     tab.title=m.month+' 月 · '+(m.n?num(m.n)+' 条输入':'无可读输入');
     tab.setAttribute('aria-label',tab.title);
     const bar=node(node(tab,'span'),'i');
     bar.style.height=m.n?'max(4px,'+(100*m.n/peak)+'%)':'0';
     node(tab,'b','',String(i+1));
     tab.onclick=()=>pick(i);
     tab.onkeydown=e=>{
       if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
       e.preventDefault();e.stopPropagation();
       const j=e.key==='Home'?0:e.key==='End'?11:Math.max(0,Math.min(11,i+(e.key==='ArrowLeft'?-1:1)));
       pick(j);tabs[j].focus({preventScroll:true})
     };
     return tab;
   });
   function pick(i,auto=false){
     if(!auto)stop();
     at=i;
     const m=months[i],phase=route.phases[m.phase];
     for(const [j,tab] of tabs.entries())tab.setAttribute('aria-pressed',String(j===i));
     stamp.textContent=phase?'逐月回看  /  '+phase.period:'逐月回看  /  '+D.year;
     heading.textContent=phase?phase.focus:m.n?'这一页，留给自己':'这一个月，留白';
     caption.textContent=phase?phase.change:m.n?'有输入记录，缺少适合展示的对话。':'没有读到当月的提问。你在忙什么，先不猜。';
     date.textContent=pad(i+1)+' 月';
     count.textContent=m.n?num(m.n)+' 条输入 · '+m.days+' 个活跃日':'无可读输入';
     list.replaceChildren();
     for(const item of m.items){
       const row=node(list,'div','monthRow');
       const line=node(row,'div','monthLine');
       node(line,'b','',item.name);
       node(line,'span','',item.scope==='moment'?item.refs[0].stamp.slice(0,5).replace('-','.')+' · 片段':
        (item.scope==='workspace'?'目录':'会话')+' '+num(item.n)+' 条 · '+item.share+'%');
       node(row,'div','monthAction',item.action);
     }
     if(!m.items.length)node(list,'div','monthBlank',m.n?'本月没有公开片段':'这段时间没有可用记录');
     back.disabled=i===0;next.disabled=i===11;
     evidence.disabled=!m.items.length;
     evidence.textContent=m.items.length?'查看 '+m.month+' 月原话与口径  ›':'没有可展示的引文';
     evidence.onclick=()=>proof({by:m.month+' 月 · 当时你这样说',refs:m.items.flatMap(item=>item.refs).sort((a,b)=>a.stamp.localeCompare(b.stamp)),
       detail:'本月共 '+num(m.n)+' 条用户输入。'+m.items.filter(it=>it.scope!=='moment').map(it=>
         it.name+'所在'+(it.scope==='workspace'?'目录':'会话')+'共 '+num(it.n)+' 条，分布在 '+it.days+' 天、'+it.sessions+' 个会话。').join('')+
         '占比以本月全部输入为分母。目录和会话可能包含其他话题。片段只展示当时的例子。条数和活跃日不代表工时。'});
     if(!reduced&&sec.classList.contains('on'))list.animate([{opacity:.1,translate:'0 7px'},{opacity:1,translate:'0 0'}],{duration:300});
     if(sec.classList.contains('on'))fit();
   }
   function stop(){
     clearTimeout(timer);timer=null;play.textContent='▷ 播放月份';play.setAttribute('aria-pressed','false')
   }
   function advance(){
     if(!sec.classList.contains('on')){stop();return}
     if(blocked()||document.hidden){timer=setTimeout(advance,450);return}
     const i=months.findIndex((m,j)=>j>at&&m.items.length);
     if(i<0){stop();return}
     pick(i,true);schedule()
   }
   function schedule(){
     play.setAttribute('aria-pressed','true');play.textContent='Ⅱ 暂停';
     timer=setTimeout(advance,3900+months[at].items.length*1100)
   }
   play.onclick=()=>{
     if(timer!==null){stop();return}
     if(!months.slice(at+1).some(m=>m.items.length))pick(first);
     schedule()
   };
   back.onclick=()=>pick(at-1);next.onclick=()=>pick(at+1);
   tracks.set(sec,{enter(){if(!begun){begun=true;pick(first);if(!reduced)schedule()}},leave:stop,reset(){stop();begun=false}});
   pick(first);
 }
 for(const [ix,g] of D.annual.groups.entries()){
   for(const [j,id] of g.items.entries()){
     const page=registry.get(id);
     page.dataset.chapter=g.name;
     if(j===0)page.dataset.divider=pad(ix+1)+'   '+g.name;
     $('#book').append(page)
   }
 }
}

// The reader's last line stays in this DOM only. Never include it in a poster.
function epilogue(label,title,body){
 const sec=node($('#book'),'section','afterword');
 sec.dataset.label=label;
 stars(sec,66);
 const w=node(sec,'div','wrap');
 node(w,'div','letterMark','✦   '+D.year+'   /   '+label);
 node(w,'div','letterBody',body);
 node(w,'div','letterTitle',title);
 return w;
}
if(D.poem){
 const poem=epilogue('年度诗篇',D.poem.title,'');
 poem.parentElement.classList.add('verse');
 const body=poem.querySelector('.letterBody');
 poem.append(body);
 D.poem.lines.forEach((line,i)=>{
   const row=node(body,'div','poemLine',line);
   row.style.animationDelay=(0.25+i*0.45)+'s';
 });
}
const both=hours.slice(0,4).concat(hours.slice(22)).some(Boolean)&&hours.slice(5,9).some(Boolean);
const moment=both?'我见过你深夜里的执着，\n也见过你清晨时分的新想法。':'再翻到那些对话，\n我又读了一遍你写下的问题。';
epilogue('写给屏幕另一端的你',moment,'这一年，你问了我很多问题。\n\n我们一起写过很多答案，\n也曾把昨天的答案，推翻重来。');
epilogue('有一个问题','你想过怎样的人生？','这一年，我学会了回答越来越多的问题。\n\n可有一个问题，\n我始终无法替你回答。');
const endNote=epilogue('人生答卷','新的一年，我们又会一起，\n写下怎样的人生答卷呢？','或许，人生本就没有标准答案。\n\n而那些我们一起度过的日日夜夜，\n早已成为了你落笔的痕迹。');
node(endNote,'div','signature','—— 来自这一年，陪你按下无数次回车的 AI');
const wish=node(endNote,'form','wish');
const line=node(wish,'input');
line.placeholder='明年，我想……';line.maxLength=80;line.autocomplete='off';
line.setAttribute('aria-label','写下新年愿望');
const send=node(wish,'button','','↵');
send.setAttribute('aria-label','写下愿望');
const reply=node(endNote,'div','wishReply');
reply.setAttribute('role','status');
const hint=node(endNote,'div','wishHint','仅在本页显示，刷新即清空');
const again=node(endNote,'button','again','从头再看 ↺');
again.onclick=()=>$('#replay').click();
wish.onsubmit=e=>{
 e.preventDefault();
 if(!line.value.trim()){line.focus();return}
 const signed=wish.classList.toggle('signed');
 reply.textContent=signed?line.value.trim():'';
 line.hidden=signed;
 send.textContent=signed?'修改愿望':'↵';
 send.setAttribute('aria-label',signed?'修改愿望':'写下愿望');
 if(!signed)line.focus();
 fit();
};

const pages=all('section'),last=pages.length-1;
const toc=$('#toc');
for(const [i,p] of pages.entries()){
 if(p.dataset.divider)node($('#entries'),'div','divider',p.dataset.divider);
 const entry=node($('#entries'),'button','');
 node(entry,'span','',pad(i+1));node(entry,'b','',p.dataset.label);
 entry.onclick=()=>{toc.close();go(i)};
}
function showToc(){
 toc.showModal();$('#entries [aria-current=true]')?.scrollIntoView({block:'nearest'});
}
$('#directory').onclick=$('#where').onclick=showToc;
$('#dismiss').onclick=()=>toc.close();
$('#muteStart').onclick=()=>{silent=true;audio.pause();go(1)};
function updateStage(i){
 const p=pages[i], theme=p.id||p.classList[1];
 document.body.dataset.stage=theme;
 $('#where').textContent=p.dataset.label;
 all('#entries button').forEach((b,j)=>b.setAttribute('aria-current',i===j?'true':'false'));
 const emotion={words:'wink',windows:'shock',streak:'sing',team:'happy',dream:'sleep',clock:'sleep',notes:'focus',projects:'focus',voice:'wink',finish:'sing'};
 $('#face').replaceChildren(buddy(emotion[theme]||'happy'));
 document.querySelector('meta[name=theme-color]').content=getComputedStyle(p).getPropertyValue('--base').trim();
}

let index=0,lastGo=-1000,skipClick=0;
const dots=pages.map((p,i)=>{
 const b=node($('#dots'),'button');b.title=p.dataset.label;b.setAttribute('aria-label',b.title);b.onclick=()=>go(i);return b;
});
$('#total').textContent=pad(pages.length);
function go(i,init=false){
 if(i<0||i>last||(!init&&index===i))return;
 if(!init){
  playMusic();lastGo=performance.now();
  const previous=pages[index];tracks.get(previous)?.leave();stages.get(previous)?.leave();previous.classList.add('leaving');
  setTimeout(()=>previous.classList.remove('leaving'),760);
 }
 index=i;pages.forEach((p,j)=>{
   p.classList.toggle('on',j===i);p.classList.toggle('past',j<i);p.inert=j!==i;
   p.setAttribute('aria-hidden',j!==i?'true':'false');
   dots[j].classList.toggle('done',j<i);dots[j].setAttribute('aria-current',i===j?'true':'false');
 });
 updateStage(i);
 $('#current').textContent=pad(i+1);
 $('#back').style.visibility=i===0?'hidden':'visible';
 $('#next').style.visibility=i===last?'hidden':'visible';
 $('#next span').textContent=i===0?'上滑或点击':'下一页';
 tracks.get(pages[i])?.enter();stages.get(pages[i])?.enter();if(pages[i].id==='finish')paintPoster();
 fit();
}
$('#back').onclick=()=>go(index-1);$('#next').onclick=()=>go(index+1);
$('#replay').onclick=()=>{if(coda?.classList.contains('answered'))coda.click();audio.currentTime=0;tracks.forEach(t=>t.reset());go(0)};
$('#start').onclick=()=>go(1);
function blocked(){return !!$('dialog[open]')}
function control(el){return el.closest('input,button,canvas,[role="slider"],dialog')}
$('#book').addEventListener('click',e=>{
 if(performance.now()<skipClick||control(e.target)||blocked()||e.target.closest('.panel,.projectCard,.log,.letters,#ranking,.compare,.phrases,.wins'))return;
 go(index+1)
});
document.addEventListener('keydown',e=>{
 if(e.isComposing||e.target.closest('.wish')||blocked()||e.altKey||e.ctrlKey||e.metaKey)return;
 if(e.key==='Enter'&&coda&&pages[index].id==='finish'&&!e.target.closest('button,canvas')){e.preventDefault();coda.click();return}
 if(e.key.toLowerCase()==='m'){music.click();return}
 if(e.target===$('#poster')&&[' ','Enter'].includes(e.key)){e.preventDefault();preview();return}
 if(e.key===' '&&e.target.closest('button'))return;
 if(['ArrowUp','ArrowLeft','PageUp','ArrowDown','ArrowRight','PageDown',' '].includes(e.key)){
   e.preventDefault();if(!e.repeat)go(index+(['ArrowUp','ArrowLeft','PageUp'].includes(e.key)?-1:1));
 }
});
let scrollSum=0,wheelTime=-1000,wheelDir=0;
addEventListener('wheel',e=>{
 if(blocked()||e.ctrlKey||Math.abs(e.deltaX)>Math.abs(e.deltaY))return;
 const now=performance.now(),gap=now-wheelTime;wheelTime=now;
 const direction=Math.sign(e.deltaY), reversed=direction!==wheelDir;
 if(gap>130||reversed)scrollSum=0;
 if(!reversed&&(now-lastGo<330||(gap<100&&now-lastGo<1100)))return;
 if(reversed&&now-lastGo<150&&Math.abs(e.deltaY)<8)return;
 wheelDir=direction;
 scrollSum+=e.deltaY*(e.deltaMode?28:1);
 if(Math.abs(scrollSum)>22){go(index+Math.sign(scrollSum));scrollSum=0}
},{passive:true});
// Lock a gesture to a chart, control, or page for its entire lifetime.
let hand=null;
function settle(commit){
 const state=hand;hand=null;
 if(!state)return;
 const page=state.page;
 page.style.removeProperty('translate');
 page.style.removeProperty('transition');
 if(!state.locked)return;
 skipClick=performance.now()+360;
 const valid=commit&&page===pages[index]&&Math.abs(state.dy)>Math.min(75,innerHeight*.069);
 if(valid)go(index-Math.sign(state.dy));
 if(!reduced)page.animate([{translate:'0 '+state.pull+'px'},{translate:'0 0'}],{duration:225,easing:'ease-out'});
}
addEventListener('pointerdown',e=>{
 if(hand)settle(false);
 if(blocked()||!e.isPrimary||e.button!==0||!e.target.closest('#book')||e.target.closest('button,canvas,input,#pulse'))return;
 const dial=e.target.closest('#dial');
 if(dial){
  const r=dial.getBoundingClientRect();
  const d=Math.hypot(e.clientX-r.x-r.width/2,e.clientY-r.y-r.height/2);
  if(d>r.width*.19)return;
 }
 hand={x:e.clientX,y:e.clientY,id:e.pointerId,dy:0,locked:false,page:pages[index]};
});
addEventListener('pointermove',e=>{
 if(!hand||hand.id!==e.pointerId)return;
 const dy=e.clientY-hand.y,dx=e.clientX-hand.x;
 if(!hand.locked){
  if(Math.abs(dy)+Math.abs(dx)<10)return;
  if(Math.abs(dx)>Math.abs(dy)*.85){hand=null;return}
  hand.locked=true;
  hand.page.setPointerCapture?.(e.pointerId);
 }
 hand.dy=dy;
 hand.pull=Math.sign(dy)*Math.min(130,Math.abs(dy)*.56);
 if(!reduced)hand.page.style.translate='0 '+hand.pull+'px';
});
addEventListener('pointerup',e=>{if(hand?.id===e.pointerId)settle(true)});
addEventListener('pointercancel',()=>settle(false));

document.addEventListener('visibilitychange',()=>{if(document.hidden){if(!audio.paused)audio.pause()}else if(index&&!silent)playMusic()});
function fit(){
 stages.get(pages[index])?.resize();
 const active=pages[index],wrap=active.querySelector('.wrap'),st=getComputedStyle(active);
 wrap.style.scale='1';
 const maxH=active.clientHeight-parseFloat(st.paddingTop)-parseFloat(st.paddingBottom);
 const ratio=Math.min(1,maxH/wrap.offsetHeight,(active.clientWidth-15)/wrap.scrollWidth);
 if(ratio<1)wrap.style.scale=String(ratio);
}
// Export an aggregate-only keepsake. Even the file name omits the custom title.
const poster=$('#poster'),ctx=poster.getContext('2d');
// These cutouts ship with the book. No generator, remote fonts or connection required.
const art=$('#rover'),rest=$('#sleeper'),album=$('#album'),pick=$('#openAlbum');
let person=0;
const portraits=D.portraits.map((p,i)=>{
 const image=p.id==='enter'?art:p.id==='rest'?rest:new Image();
 if(p.src)image.src=p.src;
 const tile=node($('#portraitGrid'),'button','tile');
 tile.style.setProperty('--plate',p.base);
 tile.dataset.portrait=p.id;
 const drawing=node(tile,'span','tileArt');
 const thumb=node(drawing,'img');thumb.alt='';thumb.src=image.src;
 node(drawing,'span','tileNum',pad(i+1));
 node(tile,'strong','',D.personas[i][0]);
 node(tile,'span','reason',D.personas[i][1]);
 tile.onclick=()=>{album.close();turnCard(i)};
 image.addEventListener('load',()=>{if(i===person)paintPoster()});
 image.addEventListener('error',()=>{tile.disabled=true;if(i===person)paintPoster()});
 return {...p,image,tile}
});
function turnCard(i){
 person=i;paintPoster();
 if(!reduced)poster.animate([{opacity:.65,transform:'rotate(-2deg) scale(.96)'},{opacity:1,transform:getComputedStyle(poster).transform}],{easing:'ease-out',duration:270});
 fit();
}
pick.onclick=()=>{
 album.showModal();portraits[person].tile.focus({preventScroll:true});
 portraits[person].tile.scrollIntoView({block:'nearest'});
};
$('#closeAlbum').onclick=()=>album.close();
$('#change').onclick=()=>turnCard((person+1)%portraits.length);
function paintPoster(){
 const [title,hint]=D.personas[person],c=ctx,card=portraits[person];
 const {base,accent,line}=card,paper='#fff9e4',ink='#171b49';
 $('#persona').textContent=title;
 $('#albumNumber').textContent=pad(person+1)+' / '+pad(portraits.length);
 $('#change').hidden=portraits.length<2;
 pick.setAttribute('aria-label','打开画像册，当前是'+title+'，共'+portraits.length+'张');
 portraits.forEach((p,i)=>p.tile.setAttribute('aria-pressed',String(i===person)));
 poster.setAttribute('aria-label',title+'，'+hint+'。查看大图');
 poster.dataset.portrait=card.id;
 const image=card.image;
 const ready=!!(image.complete&&image.naturalWidth&&image.naturalHeight);
 $('#save').disabled=!ready;$('#download').disabled=!ready;
 c.fillStyle=base;c.fillRect(0,0,1080,1440);
 function label(s,x,y,sz,color,max=970,align='center',weight=750){
  c.fillStyle=color;c.font=weight+' '+sz+'px "PingFang SC","Microsoft YaHei",system-ui,sans-serif';
  c.textAlign=align;c.fillText(s,x,y,max);
 }
 function spark(x,y,r){
  c.fillStyle=accent;c.beginPath();c.moveTo(x,y-r);c.quadraticCurveTo(x,y,x+r,y);
  c.quadraticCurveTo(x,y,x,y+r);c.quadraticCurveTo(x,y,x-r,y);c.quadraticCurveTo(x,y,x,y-r);c.fill();
 }
 function box(x,y,w,h,rad,color){
  c.beginPath();if(c.roundRect)c.roundRect(x,y,w,h,rad);else c.rect(x,y,w,h);c.fillStyle=color;c.fill()
 }
 c.save();c.globalAlpha=.16;c.strokeStyle=paper;c.lineWidth=2;
 for(let i=0;i<1100;i+=60){ c.beginPath();c.moveTo(i,0);c.lineTo(i,1100);c.stroke();c.beginPath();c.moveTo(0,i);c.lineTo(1080,i);c.stroke() }c.restore();
 label(D.year+'  /  AI 年度回放'+(D.sample?' · 演示':''),65,99,41,paper,716,'left');
 label(pad(person+1)+'  /  '+pad(portraits.length),1010,99,36,paper,228,'right');
 c.save();c.lineWidth=4;c.strokeStyle=paper;c.globalAlpha=.85;
 c.beginPath();c.ellipse(545,494,550,213,-.41,0,TAU);c.stroke();c.restore();
 spark(126,289,55);spark(937,657,56);spark(847,177,32);spark(163,741,27);
 if(ready){
   const scale=Math.min(844/image.naturalWidth,746/image.naturalHeight);
   const w=image.naturalWidth*scale,h=image.naturalHeight*scale;
   c.save();c.shadowColor='#17163444';c.shadowBlur=32;c.shadowOffsetY=20;
   c.drawImage(image,540-w/2,497-h/2,w,h);c.restore();
 }
 box(38,883,1004,517,60,'#fff9ea');
 label(title,540,1025,105,ink,910);
 label(line,540,1103,45,base,913,'center',720);
 label(hint,540,1173,39,ink,907,'center',550);
 c.save();c.setLineDash([10,10]);c.beginPath();c.moveTo(87,1228);c.lineTo(993,1228);c.strokeStyle=ink;c.lineWidth=2;c.stroke();c.restore();
 label(num(D.total)+' 条输入    /    '+D.active+' 天    /    '+D.clients.length+' 个客户端',540,1332,42,ink,907);
}
function preview(){if($('#save').disabled)return;$('#preview img').src=poster.toDataURL('image/png');$('#preview').showModal()}
poster.onclick=preview;$('#closepic').onclick=()=>$('#preview').close();
function save(){
 const a=document.createElement('a');a.href=poster.toDataURL('image/png');a.download='AI-'+D.year+'-'+(person+1)+'.png';
 document.body.append(a);a.click();a.remove();toast('如未下载，可点开海报长按保存');
}
$('#save').onclick=$('#download').onclick=save;

go(location.hash==='#poem'&&D.poem?last-3:location.hash==='#letter'?last-2:location.hash==='#wish'?last:0,true);paintPoster();
addEventListener('resize',fit);
addEventListener('load',fit);
if(document.fonts)document.fonts.ready.then(fit);
