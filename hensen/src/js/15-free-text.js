/* ---- 自由文字: 行の確保(ほかの要素を1行ずらす)と、図の上での置き方・ドラッグ ---- */
function shiftRows(y0,d,except){
  // y0 以降の行にある要素を d 行ずらす(d=+1 で1行空ける、-1 で詰める)。矢印は端ごとに判定するので、またぐ矢印は伸び縮みする
  const mv=e=>{if(e!==except&&num(e.y)>=y0-1e-9)e.y=num(e.y)+d};
  D.boxes.forEach(mv);D.rels.forEach(mv);D.owners.forEach(mv);D.lines.forEach(mv);(D.texts||[]).forEach(mv);
  D.arrows.forEach(a=>{if(num(a.y1)>=y0-1e-9)a.y1=num(a.y1)+d;if(num(a.y2)>=y0-1e-9)a.y2=num(a.y2)+d});
  if(D.groups&&D.groups.length)D.groups.forEach(g=>{if(num(g.a)>HDR&&(d>0?num(g.a)>y0:num(g.a)>=y0))g.a=num(g.a)+d});
  const br=String(S.breaks||'').trim();
  if(br)S.breaks=br.split(/[,\s、]+/).map(Number).filter(n=>isFinite(n)).map(n=>(n>HDR&&(d>0?n>y0:n>=y0))?n+d:n).join(',');
}
const rowOf=t=>Math.max(HDR,Math.floor(num(t.y)+1e-9));
function reserveOn(t){const y=rowOf(t);shiftRows(y,1,t);t.y=y;t.reserve=true}
function reserveOff(t){shiftRows(rowOf(t)+1,-1,t);t.reserve=false}
function diagPoint(cx,cy){
  for(const s of document.querySelectorAll('#pages svg[overflow="hidden"]')){
    const r=s.getBoundingClientRect();
    if(cx>=r.left&&cx<=r.right&&cy>=r.top&&cy<=r.bottom){
      const m=s.getScreenCTM();if(!m)continue;
      const p=new DOMPoint(cx,cy).matrixTransform(m.inverse());
      return {x:p.x/CW,y:p.y/RH};
    }
  }
  return null;
}
function setXY(t,xu,y){
  const np=D.periods.length;
  xu=Math.max(0,Math.min(3*np-1,Math.round(xu*2)/2));
  const p=Math.min(np-1,Math.floor(xu/3+1e-9));
  t.p=p;t.dx=Math.round((xu-3*p)*100)/100;t.y=y;
}
let placing=false;
function setPlacing(on){
  placing=on;
  const b=document.getElementById('btnText');if(b)b.classList.toggle('on',on);
  const h=document.getElementById('pages');if(h)h.classList.toggle('placing',on);
  if(on)say('文字を置く場所を、図の上でクリックしてください(やめるときはEsc)');
}
function placeText(cx,cy){
  const pt=diagPoint(cx,cy);
  if(!pt){say('図の外です。図の上をクリックしてください','err');return}
  const t=newRow('texts');t.reserve=false;
  setXY(t,pt.x,Math.max(HDR,Math.floor(pt.y)));
  if(!D.texts)D.texts=[];
  D.texts.push(t);
  reserveOn(t);                                   // 置いた行を空けるため、下にあるものを1行ずらす(あとで表の「行確保」で切り替え)
  const i=D.texts.length-1;S.__sel='texts:'+i;
  setPlacing(false);refresh();if(tabNow==='data')drawPanel();
  const el=document.querySelector(`#pages [data-e="texts:${i}"][data-f="text"]`);
  if(el){const b=el.getBoundingClientRect();openInline({key:'texts:'+i,f:'text',el},b.left,b.top)}
  say('文字を置きました。ドラッグで動かせます(行確保・枠・線は「データ」タブの「自由文字」で切り替えます)','ok');
}
function bindTextDrag(){
  const pages=document.getElementById('pages');
  pages.addEventListener('click',e=>{if(placing){e.preventDefault();placeText(e.clientX,e.clientY)}});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&placing){setPlacing(false);say('文字を置くのをやめました')}});
  pages.addEventListener('mousedown',e=>{
    if(e.button!==0||placing)return;
    const el=e.target.closest&&e.target.closest('[data-e^="texts:"]');if(!el)return;
    const i=+el.getAttribute('data-e').split(':')[1],t=D.texts[i];if(!t)return;
    const p0=diagPoint(e.clientX,e.clientY);if(!p0)return;
    e.preventDefault();
    const x0=num(t.p)*3+num(t.dx),y0=num(t.y);let moved=false,raf=0;
    const mv=ev=>{
      const p=diagPoint(ev.clientX,ev.clientY);if(!p)return;
      if(!moved&&Math.abs(ev.clientX-e.clientX)+Math.abs(ev.clientY-e.clientY)<4)return;
      moved=true;
      const ny=Math.max(HDR,t.reserve?Math.round(y0+(p.y-p0.y)):Math.round((y0+(p.y-p0.y))*2)/2);
      setXY(t,x0+(p.x-p0.x),ny);
      if(!raf)raf=requestAnimationFrame(()=>{raf=0;render()});
    };
    const up=()=>{
      document.removeEventListener('mousemove',mv);document.removeEventListener('mouseup',up);
      if(!moved){S.__sel='texts:'+i;selectFromDiagram('texts:'+i);const te=document.querySelector(`#pages [data-e="texts:${i}"][data-f="text"]`);if(te){const bb=te.getBoundingClientRect();openInline({key:'texts:'+i,f:'text',el:te},bb.left,bb.top)}return}
      if(t.reserve){                                 // 行を確保している文字は、置いた行へ移して、ほかを即ずらす
        const oy=Math.max(HDR,Math.floor(y0+1e-9)),ny=Math.max(HDR,Math.round(num(t.y)));
        shiftRows(oy+1,-1,t);
        const ny2=ny>oy?ny-1:ny;
        shiftRows(ny2,1,t);t.y=ny2;
      }
      S.__sel='texts:'+i;refresh();if(tabNow==='data')drawPanel();
    };
    document.addEventListener('mousemove',mv);document.addEventListener('mouseup',up);
  });
}
function bindDiagram(){
  bindTextDrag();
  const pages=document.getElementById('pages');
  pages.oncontextmenu=e=>{
    e.preventDefault();
    const hs=hitKeys(e.clientX,e.clientY,false);
    if(!hs.length){closePick();if(S.__sel){S.__sel=null;applySel();markRow()}return}
    if(hs.length===1){closePick();selectFromDiagram(hs[0].key)}
    else showPick(hs.map(h=>h.key),e.clientX,e.clientY);
  };
  pages.ondblclick=e=>{
    const hs=hitKeys(e.clientX,e.clientY,true);
    if(hs.length){e.preventDefault();openInline(hs[0],e.clientX,e.clientY)}
  };
  document.addEventListener('mousedown',e=>{if(!e.target.closest('#pick'))closePick()});
  document.addEventListener('keydown',e=>{if(e.key==='Escape')closePick()});
}
function drawPanel(){
  const b=PDOC.getElementById('tabbody');
  PDOC.querySelectorAll('#tabs button[data-t]').forEach(x=>x.classList.toggle('on',x.dataset.t===tabNow));
  b.className=(tabNow==='data')?'dtab':'';
  if(tabNow==='set'){b.innerHTML=settingsHtml();bindSettings()}
  else if(tabNow==='data'){b.innerHTML=dataHtml();bindData()}
  else{b.innerHTML=groupsHtml();bindGroups()}
  const info=PDOC.getElementById('pinfo');
}

if(typeof document!=='undefined'&&document.getElementById('app')){
  loadState();bindBar();drawPanel();render();bindDiagram();
  window.addEventListener('resize',()=>{if(zoomUser==null)render()});
}
