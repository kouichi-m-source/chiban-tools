/* ---- 表単位の別ウィンドウ ---- */
const popViews=new Map();            // 表id → {win, root}
function redrawTable(t,root){
  if(root.id==='tabbody'){drawPanel();return}
  const sc=root.querySelector('.tblwrap');const st=sc?[sc.scrollTop,sc.scrollLeft]:[0,0];
  root.innerHTML=popInner(t);bindData(t,root,true);
  const w=root.querySelector('.tblwrap');if(w){w.scrollTop=st[0];w.scrollLeft=st[1]}
  markRow();
}
function popInner(t){return `<h3 style="margin:0 0 6px;font-size:14px">${esc(D.title||'')} ─ ${esc(t.name)}</h3><p class="note">${esc(t.help)}</p>`+tableHtml(t,true)}
function openPop(id){
  const t=TABLES.find(x=>x.id===id);
  const old=popViews.get(id);
  if(old&&old.win&&!old.win.closed){old.win.focus();return}
  const w=window.open('','chiban_pop_'+id,'width=760,height=620');
  if(!w){alert('別ウィンドウを開けませんでした。ブラウザのポップアップ許可を確認してください。');return}
  const css=[...document.querySelectorAll('style')].map(s=>s.textContent).join('\n');
  w.document.open();
  w.document.write(`<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>${esc(t.name)} - 地番変遷図</title><style>${css}</style></head><body class="pop"><div id="popbody" class="dtab"></div></body></html>`);
  w.document.close();
  const root=w.document.getElementById('popbody');
  popViews.set(id,{win:w,root});
  redrawTable(t,root);
  w.addEventListener('beforeunload',()=>{popViews.delete(id);if(tabNow==='data')drawPanel()});
  if(tabNow==='data')drawPanel();
}
function refreshPops(skip){
  popViews.forEach((v,id)=>{
    if(!v.win||v.win.closed){popViews.delete(id);return}
    if(v.root===skip)return;
    redrawTable(TABLES.find(x=>x.id===id),v.root);
  });
}
function openPaste(t){
  const dlg=document.getElementById('dlg');
  document.getElementById('dlgT').textContent=t.name+' を貼り付け';
  const cols=t.cols.filter(c=>!(t.special&&c.k==='label'));
  document.getElementById('dlgN').textContent='表計算ソフトから、次の列の順にコピーして貼り付けてください(タブ区切り/カンマ区切り): '+cols.map(c=>c.l).join(' / ')+(t.special?'。端の列(過去・現在)は変更されません。':'')+(t.id==='arrows'?'。種類は merge か split(合筆・分筆も可)。':'');
  document.getElementById('dlgTx').value='';
  document.getElementById('dlgNo').onclick=()=>dlg.close();
  document.getElementById('dlgOk').onclick=()=>{
    const mode=document.querySelector('input[name=dm]:checked').value;
    const lines=document.getElementById('dlgTx').value.split(/\r?\n/).filter(s=>s.trim());
    const rows=lines.map(s=>{
      const cells=s.includes('\t')?s.split('\t'):s.split(',');
      const r={};
      cols.forEach((c,i)=>{
        let v=(cells[i]==null?'':cells[i]).trim();
        if(c.t==='bool')v=/^(1|true|はい|○|〇|対象|yes)$/i.test(v);
        else if(c.t==='int'||c.t==='num')v=num(v,0);
        else if(c.t==='sel')v=c.parse?c.parse(v):(/split|分筆/.test(v)?'split':'merge');
        r[c.k]=v;
      });
      if(t.special)r.kind='mid';
      return r;
    });
    if(t.special){
      const first=D.periods[0],last=D.periods[D.periods.length-1];
      const mids=mode==='append'?D.periods.slice(1,-1).concat(rows):rows;
      D.periods=[first].concat(mids,[last]);
    }else D[t.id]=mode==='append'?D[t.id].concat(rows):rows;
    dlg.close();drawPanel();refresh();
  };
  dlg.showModal();
}

