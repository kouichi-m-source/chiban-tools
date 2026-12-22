/* ---- 保存ファイル(共通JSON): common=転記表(Excelと同じ中身) / tenki=転記表アプリ専用 / hensen=変遷図アプリ専用 ---- */
const BUNDLE_APP='chiban-bundle',BUNDLE_VER=2;
let BUNDLE={rest:{},common:null};     // 読み込んだファイルのうち、このアプリが書き換えない部分(common・tenkiなど)
let BASIS='';                          // 図を作ったときの common の指紋(転記表の更新を見つけるため)
function hashCommon(c){const s=JSON.stringify(c);let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return (h>>>0).toString(16)+':'+s.length}
function wbToCommon(wb){return {sheets:wb.SheetNames.map(n=>{const rows=XLSX.utils.sheet_to_json(wb.Sheets[n],{header:1,raw:true,defval:null,blankrows:true});const h=sheetHead(rows);return Object.assign({name:n},h&&h.nl?{address:h.addr,parcel:h.pno||n}:{},{rows})})}}
function commonToWb(c){const wb=XLSX.utils.book_new();c.sheets.forEach(s=>XLSX.utils.book_append_sheet(wb,XLSX.utils.aoa_to_sheet(s.rows||[]),String(s.name).slice(0,31)));return wb}
/* ---- .chiban = zip(bundle.json + pages/…)の最小実装。画像などは展開せず、そのまま持ち越す ---- */
const CRC_T=(()=>{const t=new Uint32Array(256);for(let n=0;n<256;n++){let c=n;for(let k=0;k<8;k++)c=c&1?0xEDB88320^(c>>>1):c>>>1;t[n]=c>>>0}return t})();
function crc32(u8){let c=0xFFFFFFFF;for(let i=0;i<u8.length;i++)c=CRC_T[(c^u8[i])&255]^(c>>>8);return (c^0xFFFFFFFF)>>>0}
let ZIPSRC=null;                          // 開いたzip(ブラウザ版のみ): {file, ents:[{name,off,end,cd}]}
async function zipOpen(file){
  const size=file.size,tail=await file.slice(Math.max(0,size-65557),size).arrayBuffer(),dv=new DataView(tail);
  let e=-1;for(let i=tail.byteLength-22;i>=0;i--)if(dv.getUint32(i,true)===0x06054b50){e=i;break}
  if(e<0)throw new Error('zipの終端が見つかりません');
  const n=dv.getUint16(e+10,true),cdSize=dv.getUint32(e+12,true),cdOff=dv.getUint32(e+16,true);
  if(n===0xFFFF||cdOff===0xFFFFFFFF)throw new Error('4GBを超えるファイルには対応していません');
  const cdBuf=await file.slice(cdOff,cdOff+cdSize).arrayBuffer(),cd=new DataView(cdBuf),dec=new TextDecoder();
  let p=0;const ents=[];
  for(let i=0;i<n;i++){
    if(cd.getUint32(p,true)!==0x02014b50)throw new Error('zipの目次が壊れています');
    const method=cd.getUint16(p+10,true),csize=cd.getUint32(p+20,true),nl=cd.getUint16(p+28,true),xl=cd.getUint16(p+30,true),cl=cd.getUint16(p+32,true),off=cd.getUint32(p+42,true);
    ents.push({name:dec.decode(new Uint8Array(cdBuf,p+46,nl)),method,csize,off,cd:new Uint8Array(cdBuf.slice(p,p+46+nl+xl+cl))});
    p+=46+nl+xl+cl;
  }
  const sorted=[...ents].sort((a,b)=>a.off-b.off);sorted.forEach((x,i)=>{x.end=i+1<sorted.length?sorted[i+1].off:cdOff});
  return {file,ents};
}
async function zipBundleText(z){
  const b=z.ents.find(x=>x.name==='bundle.json');if(!b)throw new Error('この形式のファイルは開けません(bundle.json がありません)');
  const h=new DataView(await z.file.slice(b.off,b.off+30).arrayBuffer());
  const start=b.off+30+h.getUint16(26,true)+h.getUint16(28,true),blob=z.file.slice(start,start+b.csize);
  if(b.method===0)return await blob.text();
  if(b.method!==8)throw new Error('未対応の圧縮方式です');
  return await new Response(blob.stream().pipeThrough(new DecompressionStream('deflate-raw'))).text();
}
function zipBuild(src,text){
  const enc=new TextEncoder(),data=enc.encode(text),name=enc.encode('bundle.json'),crc=crc32(data);
  const u16=v=>[v&255,v>>8&255],u32=v=>[v&255,v>>8&255,v>>16&255,v>>24&255];
  const lh=new Uint8Array([0x50,0x4b,3,4,...u16(20),...u16(0x0800),...u16(0),...u16(0),...u16(0x21),...u32(crc),...u32(data.length),...u32(data.length),...u16(name.length),...u16(0),...name]);
  const parts=[lh,data],cds=[];let off=lh.length+data.length;
  const cd0=new Uint8Array([0x50,0x4b,1,2,...u16(20),...u16(20),...u16(0x0800),...u16(0),...u16(0),...u16(0x21),...u32(crc),...u32(data.length),...u32(data.length),...u16(name.length),...u16(0),...u16(0),...u16(0),...u16(0),...u32(0),...u32(0),...name]);
  cds.push(cd0);
  if(src)for(const e of src.ents){
    if(e.name==='bundle.json'||e.name.endsWith('/'))continue;
    parts.push(src.file.slice(e.off,e.end));
    const c=e.cd.slice();new DataView(c.buffer).setUint32(42,off,true);cds.push(c);off+=e.end-e.off;
  }
  const cdOff=off,cdLen=cds.reduce((a,c)=>a+c.length,0);
  const eocd=new Uint8Array([0x50,0x4b,5,6,0,0,0,0,...u16(cds.length),...u16(cds.length),...u32(cdLen),...u32(cdOff),0,0]);
  return new Blob([...parts,...cds,eocd],{type:'application/octet-stream'});
}
function makeBundle(){
  const o={app:BUNDLE_APP,ver:BUNDLE_VER,meta:{hensenSavedAt:new Date().toISOString()}};
  if(BUNDLE.common)o.common=BUNDLE.common;
  Object.keys(BUNDLE.rest||{}).forEach(k=>{o[k]=BUNDLE.rest[k]});     // tenki など、他のアプリの部分はそのまま書き戻す
  o.hensen={ver:DATA_VER,basis:BASIS,data:stripTmp(D),settings:cleanS()};
  return o;
}
let curFile={name:'',path:''};
function showName(){document.title=(curFile.name?curFile.name+' - ':'')+'地番変遷図'}
function paperLabel(){document.getElementById('btnPaper').textContent=`用紙: ${S.paper.slice(0,2).toUpperCase()} ${S.paper.slice(2)==='l'?'横':'縦'} ▾`}
function bindBar(){
  const $=id=>document.getElementById(id);
  $('psize').value=S.paper.slice(0,2);$('pori').value=S.paper.slice(2);paperLabel();$('scaleMode').value=S.scaleMode;$('pct').value=S.pct;$('margin').value=S.margin;
  $('psize').onchange=$('pori').onchange=()=>{S.paper=$('psize').value+$('pori').value;paperLabel();zoomUser=null;refresh();say('用紙を '+$('btnPaper').textContent.replace('用紙: ','').replace(' ▾','')+' にしました')};
  $('scaleMode').onchange=e=>{S.scaleMode=e.target.value;refresh()};
  $('pct').onchange=e=>{S.pct=num(e.target.value,100);refresh()};
  $('margin').onchange=e=>{S.margin=num(e.target.value,10);refresh()};
  $('zoom').oninput=e=>{zoomUser=num(e.target.value,100);render()};
  const zset=v=>{zoomUser=Math.max(20,Math.min(400,Math.round(v)));render()};
  const zcur=()=>Math.round(currentZoom(PAPERS[S.paper]||PAPERS.a4p)*100);
  $('zoomn').onchange=e=>{const v=num(e.target.value,NaN);if(isNaN(v)){render();return}zset(v)};
  $('zoomn').onkeydown=e=>{if(e.key==='Enter')e.target.blur()};
  $('zup').onclick=()=>zset((Math.floor(zcur()/20+1e-9)+1)*20);
  $('zdn').onclick=()=>zset((Math.ceil(zcur()/20-1e-9)-1)*20);
  // 右枠の幅
  const pg=$('pgrip');
  const setPW=w=>{S.panelW=Math.round(Math.max(280,Math.min(innerWidth*0.8,w)));panelEl.style.setProperty('--pw',S.panelW+'px')};
  if(S.panelW)setPW(S.panelW);
  pg.onmousedown=e=>{
    e.preventDefault();pg.classList.add('on');
    const mv=ev=>setPW(innerWidth-ev.clientX);
    const up=()=>{document.removeEventListener('mousemove',mv);document.removeEventListener('mouseup',up);pg.classList.remove('on');persist();if(zoomUser==null)render()};
    document.addEventListener('mousemove',mv);document.addEventListener('mouseup',up);
  };
  pg.ondblclick=()=>{S.panelW=0;panelEl.style.removeProperty('--pw');persist();if(zoomUser==null)render()};
  $('phandle').onclick=()=>{
    const hidden=panelEl.classList.toggle('hide'),h=$('phandle');
    h.innerHTML=hidden?'<span class="a">◀</span><span class="t">開く</span><span class="a">◀</span>':'<span class="a">▶</span><span class="t">閉じる</span><span class="a">▶</span>';
    h.title=hidden?'右の枠を開く':'右の枠を閉じる';
    zoomUser=null;render()};
  // メニュー(ファイル・ヘルプ・用紙)
  const menus=[['mFileBtn','mFile'],['mHelpBtn','mHelp'],['btnPaper','paperMenu']];
  const closeMenus=keep=>menus.forEach(([,m])=>{if(m!==keep)$(m).hidden=true});
  menus.forEach(([b,m])=>{$(b).onclick=()=>{closeMenus(m);$(m).hidden=!$(m).hidden}});
  document.onmousedown=e=>{if(!e.target.closest('.drop'))closeMenus()};
  document.onkeyup=e=>{if(e.key==='Escape')closeMenus()};
  const item=(id,fn)=>{$(id).onclick=()=>{closeMenus();fn()}};
  item('miLoad',()=>$('btnLoad').click());
  item('miSave',()=>saveFile(false));
  item('miSaveAs',()=>saveFile(true));
  const doPrint=()=>{say('印刷/PDF出力の画面を開きました');window.print()};
  window.addEventListener('afterprint',()=>say('印刷/PDF出力の画面を閉じました'));
  item('miPrint',doPrint);
  item('miHelp',()=>openHelp());
  $('btnHelp').onclick=()=>{closeMenus();openHelp()};
  $('helpClose').onclick=()=>$('help').close();
  $('btnPrint').onclick=doPrint;
  $('btnText').onclick=()=>setPlacing(!placing);
  const defName=()=>((D.title||'').replace(/地番変遷図/g,'地番データ')||'地番データ').replace(/[\\/:*?"<>|\s]+/g,'_')+'.chiban';
  const nat=()=>(window.pywebview&&window.pywebview.api)?window.pywebview.api:null;   // exe版(pywebview)のときだけ有る
  async function saveFile(as){
    const text=JSON.stringify(makeBundle(),null,1),api=nat();
    if(api){
      const r=await api.save_file(curFile.name||defName(),text,as?'':curFile.path);
      if(r&&r.ok){curFile={name:r.name,path:r.path};showName();say('保存しました: '+r.name,'ok')}
      else if(r&&r.error){palert('保存できませんでした: '+r.error);say('保存できませんでした: '+r.error,'err')}
      else say('保存をやめました');
      return;
    }
    const blob=zipBuild(ZIPSRC,text);                 // bundle.json を作り直し、画像などは持ち越す
    const a=document.createElement('a');a.href=URL.createObjectURL(blob);
    a.download=(curFile.name||defName()).replace(/\.json$/i,'.chiban');a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),2000);
    say('ファイルを書き出しました: '+a.download+'(保存先はブラウザの設定です)','ok');
  }
  $('btnSave').onclick=()=>saveFile(false);
  const askReplace=()=>!(D.boxes.length||D.owners.length||D.arrows.length||D.lines.length)||
    pconfirm('いまの図を、これから選ぶファイルの内容に置き換えます。よろしいですか?\n(保存していない変更は消えます)');
  $('btnLoad').onclick=async()=>{
    if(!askReplace()){say('読み込みをやめました');return}
    const api=nat();
    if(!api){$('file').click();return}
    const r=await api.open_file();
    if(r&&r.ok){
      if(r.kind==='xlsx')loadExcel(Uint8Array.from(atob(r.data),c=>c.charCodeAt(0)));
      else loadText(r.text,r.name,r.path);
    }else if(r&&r.error){palert('開けませんでした: '+r.error);say('開けませんでした: '+r.error,'err')}
    else say('読み込みをやめました');
  };
  window.addEventListener('pywebviewready',async()=>{
    const api=nat();if(!api)return;
    $('miSaveAs').disabled=false;$('miSaveAs').title='';
    const r=await api.startup_file();                       // .chiban をダブルクリックして起動した場合
    if(r&&r.ok)loadText(r.text,r.name,r.path);else if(r&&r.error){palert('開けませんでした: '+r.error);say('開けませんでした: '+r.error,'err')}
  });
  $('repOk').onclick=()=>$('rep').close();
  function loadExcel(bytes){
    if(typeof XLSX==='undefined'){palert('Excel読み込み部品がありません');return}
    try{
      const wb=XLSX.read(bytes,{type:'array'});
      const res=importWorkbook(wb,XLSX);
      D=normData(res.data);sortAllRows();zoomUser=null;
      BUNDLE={rest:{},common:wbToCommon(wb)};BASIS=hashCommon(BUNDLE.common);
      ZIPSRC=null;curFile={name:'',path:''};showName();if(nat())nat().reset_source();
      bindBar();drawPanel();refresh();
      showReport(res);
      say(`Excelを読み込みました: 地番 ${res.info.nodes} 件、本体 ${res.info.rows} 行`+(res.warn.length?`(確認が必要な点 ${res.warn.length} 件)`:''),'ok');
    }catch(err){palert('読み込めませんでした: '+err.message);say('読み込めませんでした: '+err.message,'err')}
  }
  function showReport(res){
      const i=res.info;
      $('repBody').innerHTML=`<p>地番シート ${i.sheets} 枚 → 地番 ${i.nodes} 件、年の列 ${i.periods} 本、本体 ${i.rows} 行を作りました。<br>読み飛ばしたシート: ${i.skipped.map(esc).join('、')||'なし'}</p>`+
        (i.noDateOwners?`<p>日付のない所有者記載が ${i.noDateOwners} 件ありました(図に入れていません)。</p>`:'')+
        (res.warn.length?`<p><b>確認が必要な点 ${res.warn.length} 件</b>(図は作成済みです。内容を見て不要なものを削除してください)</p><ul>${res.warn.map(w=>`<li>${esc(w)}</li>`).join('')}</ul>`:'<p>確認が必要な点はありませんでした。</p>');
      $('rep').showModal();
  }
  function loadText(text,name,path){try{
      const j=JSON.parse(text);
      if(!j||typeof j!=='object'||Array.isArray(j))throw new Error('JSONの形式が違います');
      if(j.app&&j.app!==BUNDLE_APP)throw new Error(`これは「${j.app}」のデータです。地番変遷図アプリでは読めません`);
      let hs=j.hensen;const legacy=!j.app&&j.data&&j.settings;
      if(legacy)hs={ver:j.ver,data:j.data,settings:j.settings};
      if(!j.app&&!legacy)throw new Error('地番変遷図のデータ(または転記表の入ったデータ)ではありません');
      const rest={};Object.keys(j).forEach(k=>{if(!['app','ver','meta','common','hensen'].includes(k)&&!(legacy&&(k==='data'||k==='settings')))rest[k]=j[k]});
      const common=(j.common&&Array.isArray(j.common.sheets))?j.common:null;
      const hasFig=!!(hs&&hs.data&&hs.settings);
      if(!hasFig&&!common)throw new Error('図のデータも転記表のデータも入っていません');
      let regen=!hasFig;
      if(hasFig&&common&&hs.basis&&hs.basis!==hashCommon(common))
        regen=pconfirm('転記表のデータが、図を作ったあとに更新されています。\n\nOK: 転記表から図を作り直す(図の手直しは失われます)\nキャンセル: 保存されている図をそのまま使う');
      BUNDLE={rest,common};
      if(hs&&hs.settings)S=Object.assign({},DEFAULT_S,hs.settings);
      if(regen){
        const res=importWorkbook(commonToWb(common),XLSX);
        D=normData(res.data);sortAllRows();zoomUser=null;BASIS=hashCommon(common);
        bindBar();drawPanel();refresh();showReport(res);
        say(`${name||'ファイル'} を読み込み、転記表から図を作り直しました`,'ok');
      }else{
        D=normData(hs.data);sortAllRows();BASIS=common?hashCommon(common):(hs.basis||'');
        bindBar();drawPanel();refresh();
        say(`${name||'ファイル'} を読み込みました`,'ok');
      }
      curFile={name:name||'',path:path||''};showName();return true;
    }catch(err){palert('読み込めませんでした: '+err.message);say('読み込めませんでした: '+err.message,'err');return false}}
  window.__loadText=loadText;
  $('file').onchange=e=>{
    const f=e.target.files[0];if(!f)return;
    e.target.value='';
    (async()=>{try{
      if(/\.(xlsx|xlsm|xls)$/i.test(f.name)){loadExcel(new Uint8Array(await f.arrayBuffer()));return}
      const head=new Uint8Array(await f.slice(0,4).arrayBuffer());
      if(head[0]===0x50&&head[1]===0x4b){                          // zip形式の .chiban
        const z=await zipOpen(f),text=await zipBundleText(z);
        if(loadText(text,f.name,''))ZIPSRC=z;
      }else{
        const text=await f.text();
        if(loadText(text,f.name,''))ZIPSRC=null;
      }
    }catch(err){palert('読み込めませんでした: '+err.message);say('読み込めませんでした: '+err.message,'err')}})();
  };
  document.querySelectorAll('#tabs button[data-t]').forEach(b=>b.onclick=()=>{tabNow=b.dataset.t;drawPanel()});
}

