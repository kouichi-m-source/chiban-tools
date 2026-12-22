/* ===================== 図とデータの連結(右クリックで選択 / 行を選ぶと図が光る / ダブルクリックで文字修正) ===================== */
const KIND={boxes:'ボックス',rels:'ラベル',owners:'所有者',lines:'系統線',arrows:'矢印',texts:'自由文字'};
function selLabel(key){
  const [tb,i]=key.split(':');const e=D[tb]&&D[tb][+i];if(!e)return key;
  if(tb==='boxes')return `ボックス「${e.no||''}」`+(e.use?`(地目 ${e.use})`:'');
  if(tb==='rels')return `ラベル「${e.text||''}」`;
  if(tb==='texts')return `自由文字「${String(e.text||'').slice(0,18)}」`;
  if(tb==='owners')return `所有者「${String(e.text||'').slice(0,18)}」`;
  if(tb==='arrows')return `${e.type==='split'?'分筆':'合筆'}の矢印`;
  return `系統線(行 ${e.y})`;
}
function applySel(scroll){
  document.querySelectorAll('.selgl').forEach(n=>n.remove());
  const key=S.__sel;if(!key||key.startsWith('texts:'))return;
  let first=null;
  document.querySelectorAll(`[data-e="${key}"]`).forEach(el=>{
    let bb;try{bb=el.getBBox()}catch(e){return}
    const r=document.createElementNS('http://www.w3.org/2000/svg','rect');
    r.setAttribute('class','gl selgl');r.setAttribute('x',bb.x-4);r.setAttribute('y',bb.y-4);r.setAttribute('width',bb.width+8);r.setAttribute('height',bb.height+8);
    r.setAttribute('rx',4);r.setAttribute('fill','#ffd400');r.setAttribute('fill-opacity','0.5');r.setAttribute('pointer-events','none');
    el.parentNode.insertBefore(r,el);
    if(!first)first=r;
  });
  if(scroll&&first)first.scrollIntoView({block:'center',inline:'nearest',behavior:'smooth'});
}
function markRow(){
  const roots=[];
  if(tabNow==='data')roots.push([PDOC.getElementById('tabbody'),tblNow]);
  popViews.forEach((v,id)=>{if(v.win&&!v.win.closed)roots.push([v.root,id])});
  roots.forEach(([r])=>r.querySelectorAll('tr.rsel').forEach(x=>x.classList.remove('rsel')));
  if(!S.__sel)return null;
  const [tb,i]=S.__sel.split(':');let first=null;
  roots.forEach(([r,id])=>{
    if(id!==tb)return;
    const tr=r.querySelector(`tr[data-row="${i}"]`);
    if(tr){tr.classList.add('rsel');if(!first)first=tr}
  });
  return first;
}
function selectFromDiagram(key){          // A: 図 → 表の行
  S.__sel=key;const [tb]=key.split(':');
  const pv=popViews.get(tb);
  if(pv&&pv.win&&!pv.win.closed){
    const tr=markRow();if(tr)tr.scrollIntoView({block:'center',behavior:'smooth'});
    applySel(false);return;
  }
  tblNow=tb;tabNow='data';
  panelEl.classList.remove('hide');
  drawPanel();
  const tr=markRow();if(tr)tr.scrollIntoView({block:'center',behavior:'smooth'});
  applySel(false);
}
function selectFromRow(tb,i){             // B: 表の行 → 図
  S.__sel=tb+':'+i;markRow();applySel(true);
}
function closePick(){const p=document.getElementById('pick');if(p)p.remove()}
function pickItemHtml(key){return `<button data-pk="${key}">${esc(selLabel(key))}</button>`}   // 一覧の見た目はここと #pick のCSSで変える
function showPick(keys,x,y){
  closePick();
  const d=document.createElement('div');d.id='pick';
  d.innerHTML=`<div class="ph">重なっている要素を選んでください</div>`+keys.map(pickItemHtml).join('');
  document.body.appendChild(d);
  const w=d.offsetWidth,h=d.offsetHeight;
  d.style.left=Math.max(4,Math.min(x,innerWidth-w-4))+'px';d.style.top=Math.max(4,Math.min(y,innerHeight-h-4))+'px';
  d.querySelectorAll('[data-pk]').forEach(b=>{
    b.onmouseenter=()=>{S.__sel=b.dataset.pk;applySel(false)};
    b.onclick=()=>{closePick();selectFromDiagram(b.dataset.pk)};
  });
}
function hitKeys(x,y,needField){
  const keys=[],seen=new Set();
  const add=(el)=>{const k=el.getAttribute('data-e');if(!k)return;if(needField&&!el.getAttribute('data-f'))return;
    const id=needField?k+'|'+el.getAttribute('data-f'):k;if(!seen.has(id)){seen.add(id);keys.push({key:k,f:el.getAttribute('data-f'),el})}};
  document.elementsFromPoint(x,y).forEach(el=>{if(el.closest('#pages')&&el.hasAttribute&&el.hasAttribute('data-e'))add(el)});
  document.querySelectorAll('#pages [data-e]:not(.hit)').forEach(el=>{
    const b=el.getBoundingClientRect();
    if(x>=b.left-3&&x<=b.right+3&&y>=b.top-3&&y<=b.bottom+3)add(el);
  });
  return keys;
}
function openInline(h,x,y){
  const old=document.getElementById('inl');if(old)old.remove();
  const [tb,i]=h.key.split(':');const row=D[tb][+i];if(!row)return;
  const inp=document.createElement('input');inp.id='inl';inp.value=row[h.f]==null?'':row[h.f];
  const b=h.el.getBoundingClientRect();
  inp.style.left=Math.max(4,Math.min(b.left-6,innerWidth-250))+'px';inp.style.top=Math.max(4,b.top-6)+'px';inp.style.width=Math.max(140,b.width+30)+'px';
  document.body.appendChild(inp);inp.focus();inp.select();
  let done=false;
  const fin=ok=>{if(done)return;done=true;if(ok&&inp.value!==String(row[h.f]==null?'':row[h.f])){row[h.f]=inp.value;S.__sel=h.key;refresh();if(tabNow==='data')drawPanel()}inp.remove()};
  inp.onkeydown=e=>{if(e.key==='Enter')fin(true);else if(e.key==='Escape')fin(false)};
  inp.onblur=()=>fin(true);
}
