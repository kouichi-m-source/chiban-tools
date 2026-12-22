/* ===================== UI ===================== */
let zoomUser=null, tabNow='set';
const PDOC=(typeof document!=='undefined')?document:null;
const panelEl=(typeof document!=='undefined'&&document.getElementById('panel'))||null;
const pconfirm=m=>confirm(m);
const palert=m=>alert(m);
// ボタンの右に、直前の処理の結果を出す(kind: 'ok' 成功 / 'err' 失敗 / なし=ふつう)
function say(text,kind){
  const m=document.getElementById('msg');if(!m)return;
  const t=new Date().toLocaleTimeString('ja-JP',{hour:'2-digit',minute:'2-digit'});
  m.textContent=t+'  '+text;m.title=text;m.className=kind||'';
  void m.offsetWidth;m.classList.add('flash');
}
const STORE_KEY='chibanHensenzu.v2';
function emptyData(){return structuredClone(DEFAULT_DATA)}
function normData(d){
  d.title=d.title||'地番変遷図';
  ['boxes','rels','owners','lines','arrows','texts'].forEach(k=>{if(!Array.isArray(d[k]))d[k]=[]});
  if(!Array.isArray(d.periods)||d.periods.length<2)d.periods=emptyData().periods;
  d.texts.forEach(t=>{if(t.under){t.line=t.line||'bot'}delete t.under});
  if(!Array.isArray(d.groups))d.groups=null;
  if(!Array.isArray(d.trash))d.trash=[];
  return d;
}
function loadState(){
  D=emptyData();S=Object.assign({},DEFAULT_S);
  try{
    // 図のデータは保存しない(閉じたら消える)。設定だけ引き継ぐ。以前の版が残したデータは消去する
    const j=JSON.parse(localStorage.getItem(STORE_KEY)||'null');
    if(j&&j.settings){S=Object.assign({},DEFAULT_S,j.settings);if(j.data){delete j.data;localStorage.setItem(STORE_KEY,JSON.stringify(j))}}
  }catch(e){}
}
let saveT=null;
function persist(){
  clearTimeout(saveT);
  saveT=setTimeout(()=>{try{localStorage.setItem(STORE_KEY,JSON.stringify({ver:DATA_VER,settings:cleanS()}))}catch(e){}},300);
}
function cleanS(){const o={};for(const k in S)if(k.slice(0,2)!=='__')o[k]=S[k];return o}
function stripTmp(d){return JSON.parse(JSON.stringify(d,(k,v)=>k[0]==='_'?undefined:v))}

function render(){
  const L=prep();
  const plan=planPages(L);
  document.getElementById('pagestyle').textContent=`@page{size:${plan.P.w}mm ${plan.P.h}mm;margin:0}`;
  const host=document.getElementById('pages');
  const mainEl=document.getElementById('main'),sc=mainEl.scrollTop;
  document.getElementById('hint').innerHTML=(!D.boxes.length&&!D.owners.length&&!D.arrows.length&&!D.lines.length)
    ?'<div class="empty-hint"><b>データがまだありません。</b><br>「地番データ読み込み」で .chiban か転記表の Excel を開くか、右の「データ」タブの表に入力・貼り付けしてください。<br>右の枠は、縦長の取っ手(▶ / ◀)で閉じたり開いたりできます。</div>':'';
  const z=currentZoom(plan.P);
  const pw=plan.P.w/MMPX*z,ph=plan.P.h/MMPX*z;
  const n=plan.pages.length;
  host.innerHTML=plan.pages.map((pg,i)=>`
    <div class="pwrap" style="width:${f2(pw)}px;height:${f2(ph)}px">
      <div class="page" style="width:${plan.P.w}mm;height:${plan.P.h}mm;transform:scale(${z})">
        <div style="position:absolute;left:${f2(Math.max(plan.m,(plan.P.w-(L.Wd+2*PAD)*plan.k*MMPX)/2))}mm;top:${plan.m}mm">${pageSvg(L,plan,i)}</div>
        <div class="foot" style="bottom:${Math.max(2,plan.m*0.35)}mm">${esc(D.title)}　${i+1} / ${n}</div>
      </div>
    </div>`).join('');
  mainEl.scrollTop=sc;
  applySel(false);
  document.getElementById('zoomv').textContent=Math.round(z*100)+'%';
  document.getElementById('zoom').value=Math.round(z*100);
  {const zn=document.getElementById('zoomn');if(zn&&document.activeElement!==zn)zn.value=Math.round(z*100)}
  document.getElementById('pctBox').style.display=S.scaleMode==='pct'?'':'none';
  const info=PDOC.getElementById('pinfo');
  if(info)info.textContent=`${n}枚 / 倍率 ${Math.round(plan.k*100)}% / 本体 ${L.maxY-HDR} 行`;
}
function currentZoom(P){
  if(zoomUser!=null)return zoomUser/100;
  const avail=document.getElementById('main').clientWidth-40;
  const pagePx=P.w/MMPX;
  return Math.max(0.25,Math.min(1,avail/pagePx));
}
function refresh(skip){
  render();persist();
  if(popViews.size)refreshPops(skip);
  if(skip&&skip.id!=='tabbody'&&tabNow==='data'&&typeof drawPanel==='function')drawPanel();
}

