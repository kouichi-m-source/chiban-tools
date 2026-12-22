/* ===================== 転記表の読み込み ===================== */
const PARCEL_RE=/又?[\d?]+(?:-[\d?]+)*/g;
const q0=s=>+String(s).replace(/\?/g,'0');
function normStr(s){
  return String(s==null?'':s).replace(/[０-９]/g,c=>String.fromCharCode(c.charCodeAt(0)-0xFEE0))
    .replace(/[－―−‐–—]/g,'-').replace(/\r/g,'');
}
function parseDateAny(v){
  if(v==null||v==='')return null;
  if(typeof v==='number'&&v>20000&&v<80000){const dd=new Date(Math.round((v-25569)*86400000));return {y:dd.getUTCFullYear(),m:dd.getUTCMonth()+1,d:dd.getUTCDate()}}
  if(v instanceof Date)return {y:v.getFullYear(),m:v.getMonth()+1,d:v.getDate()};
  let s=normStr(v).replace(/[．。]/g,'.').replace(/\s/g,'');
  let m=s.match(/^([MTSHR])(.*)$/i);
  if(m){
    const e=m[1].toUpperCase();
    const toks=m[2].replace(/[年月]/g,'.').replace(/日/g,'').split('.').filter(t=>t!=='');
    if(!toks.length||!/^[\d?]+$/.test(toks[0]))return null;
    let ty,tm=null,td=null;
    if(toks[0].length>=3&&toks.length<=2){ty=toks[0].slice(0,2);tm=toks[0].slice(2);td=toks[1]!=null?toks[1]:null}
    else{ty=toks[0];tm=toks[1]!=null?toks[1]:null;td=toks[2]!=null?toks[2]:null}
    const qq={};
    if(/\?/.test(ty))qq.qy=ty;
    if(tm!=null&&/\?/.test(tm))qq.qm=tm;
    if(td!=null&&/\?/.test(td))qq.qd=td;
    let yr=q0(ty),mo=tm!=null?q0(tm):null,dy=td!=null?q0(td):null;
    if(!qq.qm&&mo!=null&&!(mo>=1&&mo<=12))mo=null;
    if(!qq.qd&&dy!=null&&(!(dy>=1&&dy<=31)||mo==null))dy=null;
    return Object.assign({e,n:yr,y:ERAS[e].off+yr,m:mo,d:dy},qq);
  }
  m=s.match(/^(\d{4})(?:[./-](\d{1,2}))?(?:[./-](\d{1,2}))?/);
  if(m)return {y:+m[1],m:m[2]?+m[2]:null,d:m[3]?+m[3]:null};
  m=s.match(/^(明治|大正|昭和|平成|令和)(\d+)年?(?:(\d+)月)?(?:(\d+)日)?/);
  if(m){const e={明治:'M',大正:'T',昭和:'S',平成:'H',令和:'R'}[m[1]];return {e,n:+m[2],y:ERAS[e].off+ +m[2],m:m[3]?+m[3]:null,d:m[4]?+m[4]:null}}
  return null;
}
const dkey=dt=>dt&&dt.y?dt.y*10000+(dt.m||0)*100+(dt.d||0):0;
function parcelNo(a){const k=a.replace(/^又/,'').split('-').map(q0);return [a.startsWith('又')?1:0,...k]}
function cmpNo(a,b){const x=parcelNo(a),y=parcelNo(b);for(let i=0;i<Math.max(x.length,y.length);i++){const d=(x[i]||0)-(y[i]||0);if(d)return d}return 0}

function splitAddr(b1){
  const s=normStr(b1).replace(/\s/g,'');
  const m=s.match(/(又?[\d?]+(?:-[\d?]+)*)(?:[（(]([^）)]*)[）)])?$/);
  if(!m)return null;
  const al=m[2]?(m[2].match(/又?\d+(?:-\d+)*/)||[null])[0]:null;
  return {id:m[1],alias:al,prefix:s.slice(0,m.index)};
}
function guessTitle(prefix){
  // 所在は地番ごとに1つ。図の題名にだけ、使われている所在を重複なしで「/」で並べる
  const list=[];
  (Array.isArray(prefix)?prefix:[prefix]).forEach(x=>String(x||'').split(/[\/／]/).forEach(a=>{a=a.trim();if(a&&!list.includes(a))list.push(a)}));
  if(!list.length)return '地番変遷図';
  const fmt=a=>{const m=a.match(/^(.+?[区郡])(.+)$/);return m?`${m[1]} ${m[2]}`:a};
  return list.map(fmt).join('/')+' 地番変遷図';
}
// 転記表のシート(二次元配列)から、2行目の「所在」「地番」を読む。新しい様式: A2=所在 B2=値 C2=地番 D2=値(データは5行目から)。旧様式ならnl=false
function sheetHead(rows){
  // いまの様式(ver 3): 1行目が A=所在 B=値 C=地番 D=値、2〜3行目が見出し、データは4行目から
  const c0=(r,c)=>{const v=rows[r]&&rows[r][c];return v==null?'':normStr(v).trim()};
  if(c0(0,0).replace(/\s/g,'')==='所在'&&c0(0,2).replace(/\s/g,'')==='地番')
    return {hr:0,hc:0,nl:true,v3:true,ds:3,addr:c0(0,1),pno:c0(0,3)};
  let hr=-1,hc=-1;
  for(let r=0;r<Math.min(rows.length,8)&&hr<0;r++)for(let c=0;c<(rows[r]||[]).length;c++)if(normStr(rows[r][c]).replace(/\s/g,'')==='登記地番'){hr=r;hc=c;break}
  if(hr<0)return null;
  const cv=(r,c)=>{const v=rows[r]&&rows[r][c];return v==null?'':normStr(v).trim()};
  const nl=cv(hr+1,hc).replace(/\s/g,'')==='所在';
  return {hr,hc,nl,ds:hr+(nl?4:3),addr:nl?cv(hr+1,hc+1):'',pno:nl?cv(hr+1,hc+3):''};
}

function importWorkbook(wb,XL){
  const warn=[],info={sheets:0,skipped:[],noDateOwners:0};
  const nodes=new Map(),aliasMap=new Map();
  const sheets=[];
  let prefix='';const addrs=[];
  const seenId=new Map();
  // --- 1. シートの読み取り ---
  wb.SheetNames.forEach(sn=>{
    if(/^地番リスト/.test(sn)||sn==='用語処理'){info.skipped.push(sn);return}
    const ws=wb.Sheets[sn];
    const rows=XL.utils.sheet_to_json(ws,{header:1,raw:true,defval:null,blankrows:true});
    if(!rows.length){info.skipped.push(sn);return}
    const hd=sheetHead(rows);
    if(!hd){info.skipped.push(sn);return}
    const {hr,hc}=hd;
    let b1=hd.v3?(hd.addr+hd.pno):'';if(!hd.v3)for(let c=hc+1;c<rows[hr].length;c++){const v=normStr(rows[hr][c]).trim();if(v){b1=v;break}}
    const ad=splitAddr(b1);
    const excl=/除外/.test(sn)||/除外/.test(b1);
    const sname=normStr(sn).replace(/[（(][^）)]*除外[^）)]*[）)]/g,'').replace(/除外/g,'');
    const sm=sname.match(PARCEL_RE);
    let id=null,memo=[];
    if(ad)id=ad.id;
    else if(sm)id=sm[0];
    if(!id&&hd.pno){const m2=hd.pno.replace(/\s/g,'').match(PARCEL_RE);if(m2)id=m2[0]}
    if(!id){warn.push(`シート「${sn}」: 地番を読み取れませんでした(読み込まず)`);return}
    const saddr=hd.addr||(ad&&ad.prefix)||'';          // この地番の所在(新様式は2行目、旧様式はB1の前半)
    if(sm&&ad){const strip=x=>x.replace(/^又/,'');
      if(strip(sm[0])!==strip(ad.id)&&strip(sm[0])!==strip(ad.alias||''))warn.push(`シート「${sn}」: セルの地番(${ad.id})とシート名の地番(${sm[0]})が違います`)}
    if(saddr&&!addrs.includes(saddr))addrs.push(saddr);
    if(ad&&!prefix&&ad.prefix)prefix=ad.prefix;
    if(seenId.has(id)){
      warn.push(`地番 ${id} のシートが複数あります(「${seenId.get(id)}」と「${sn}」)。後のものを「${id}(重複)」として扱います`);
      id=id+'(重複)';memo.push('地番が重複');
    }
    seenId.set(id,sn);
    if(ad&&ad.alias){aliasMap.set(ad.alias,id)}
    sheets.push({sn,id,rows,excl,memo,label:id,hr,ds:hd.ds,addr:saddr});
  });
  info.sheets=sheets.length;
  if(!sheets.length)throw new Error('地番シート(1行目が「所在」「地番」の形、または以前の「登記地番」で始まる形)が見つかりませんでした');
  const known=new Set(sheets.map(s=>s.id));
  const resolve=t=>{
    if(aliasMap.has(t)&&!known.has(t))return aliasMap.get(t);
    if(known.has(t))return t;
    if(!t.startsWith('又')&&known.has('又'+t))return '又'+t;
    return t;
  };
  const mk=(id,sheet)=>{
    if(!nodes.has(id))nodes.set(id,{id,label:id,hasSheet:false,excl:false,memo:[],owners:[],evRows:[],uses:[],absorbs:[],children:[],createdBy:null,closedInto:null});
    return nodes.get(id);
  };
  sheets.forEach(s=>{const n=mk(s.id);n.hasSheet=true;n.excl=s.excl;n.memo=s.memo.slice();n.addr=s.addr});
  const mergeEdges=[],splitEdges=[];
  const addEdge=(list,e,ka,kb)=>{
    const f=list.find(x=>x[ka]===e[ka]&&x[kb]===e[kb]);
    if(!f){list.push(e);return}
    if(dkey(e.dt)>0&&(dkey(f.dt)===0||(!f.dt.m&&e.dt.m)))f.dt=e.dt;
  };
  // --- 2. 行の解釈 ---
  sheets.forEach(s=>{
    const self=s.id,P=nodes.get(self);
    const isSelf=t=>{const r=resolve(t);return r===self};
    for(let i=s.ds;i<s.rows.length;i++){
      const r=s.rows[i];if(!r)continue;
      const dt=parseDateAny(r[0]);
      const cell=j=>{const v=r[j];return v==null?'':String(v).trim()};
      if(!cell(0)&&![1,2,3,4,5,6,7,8].some(j=>cell(j)))continue;
      if(cell(0)&&!dt)warn.push(`シート「${s.sn}」${i+1}行目: 日付「${cell(0)}」を読み取れませんでした`);
      const where=`シート「${s.sn}」${i+1}行目`;
      // 合筆
      if(cell(1)){
        const t=normStr(cell(1)).replace(/\s/g,'');
        const toks=(t.match(PARCEL_RE)||[]).map(resolve).filter(x=>x!==self);
        if(/(を|を合筆)$/.test(t)&&toks.length){toks.forEach(x=>addEdge(mergeEdges,{src:x,dst:self,dt,where},'src','dst'))}
        else if(/(へ|に)(（閉鎖）|\(閉鎖\))?$/.test(t)||/閉鎖/.test(t)){
          if(toks.length){addEdge(mergeEdges,{src:self,dst:toks[0],dt,where},'src','dst')}
          else warn.push(`${where}: 合筆の相手の地番を読み取れませんでした「${cell(1)}」`);
        }else warn.push(`${where}: 合筆の記載を解釈できませんでした「${cell(1)}」`);
      }
      // 分筆
      if(cell(2)){
        const t=normStr(cell(2)).replace(/\s/g,'');
        const toks=(t.match(PARCEL_RE)||[]).map(resolve);
        if(/(から|より)/.test(t)&&toks.length){addEdge(splitEdges,{parent:toks[0],child:self,dt,where},'parent','child')}
        else if(/へ$/.test(t)&&toks.length){
          toks.filter(x=>x!==self).forEach(x=>addEdge(splitEdges,{parent:self,child:x,dt,where},'parent','child'));
        }else if(/^[?？]+$/.test(t)){addEdge(splitEdges,{parent:self,child:'?',dt,where},'parent','child');warn.push(`${where}: 分筆の相手が「?」です。分筆先「?」として図に入れました`)}
        else warn.push(`${where}: 分筆の記載を解釈できませんでした「${cell(2)}」`);
      }
      if(cell(3))P.uses.push(cell(3));
      if(cell(4))P.memo.push('換地処分: '+cell(4));
      const own=j=>{if(!cell(j))return;
        const nm=cell(j).replace(/\s*\n\s*/g,' ');
        if(!dt||!dt.y){info.noDateOwners++;P.owners.push({name:nm,dt:null,row:i,first:!P.hadOwner})}
        else P.owners.push({name:nm,dt});
        P.hadOwner=true};
      if((cell(1)||cell(2))&&dt&&dt.y)P.evRows.push({i,y:dt.y});
      own(5);own(6);
      for(const j of [7,8])if(cell(j))P.memo.push(cell(j).replace(/\s*\n\s*/g,' '));
    }
  });
  // --- 3. 参照だけの地番(シートなし)を作る ---
  mergeEdges.forEach(e=>{mk(e.src);mk(e.dst)});
  splitEdges.forEach(e=>{mk(e.parent);mk(e.child)});
  // --- 4. 欠番再開(合筆で消えた後に、同じ地番が分筆で新設される) ---
  mergeEdges.forEach(e=>{
    const se=splitEdges.find(x=>x.child===e.src);
    if(se&&dkey(se.dt)>dkey(e.dt)&&dkey(e.dt)>0){
      const old=e.src+'(旧)';
      const o=mk(old);o.label=old;o.memo.push('欠番再開');
      warn.push(`${e.src}: ${fmtDate({...e.dt})||'?'} に ${e.dst} へ合筆された後、再び分筆で新設されています。前の分を「${old}」として図に入れました(欠番再開の疑い。不要なら削除してください)`);
      e.src=old;
    }
  });
  // --- 5. 期間(年)の決定 ---
  const evs=[];
  mergeEdges.forEach(e=>evs.push(e));splitEdges.forEach(e=>evs.push(e));
  const okE=e=>{if(e.dt&&e.dt.y)return true;warn.push(`${e.where}: 日付がないため、${e.src?`${e.src}→${e.dst}の合筆`:`${e.parent}→${e.child}の分筆`}を図に入れませんでした`);return false};
  const mergeOK=mergeEdges.filter(okE),splitOK=splitEdges.filter(okE);
  const years=[...new Set([...mergeOK,...splitOK].map(e=>e.dt.y))].sort((a,b)=>a-b);
  const kOf=new Map(years.map((y,i)=>[y,i+1]));
  const periods=[{label:'過去',kind:'past',era:'',year:'',month:''}];
  years.forEach(y=>{
    const ms=[...mergeOK,...splitOK].filter(e=>e.dt.y===y&&e.dt.m).map(e=>e.dt.m);
    const lo=ms.length?Math.min(...ms):0,hi=ms.length?Math.max(...ms):0;
    periods.push({kind:'mid',year:`${y}年`,era:eraLabel(y),month:!lo?'':(lo===hi?`${lo}月`:`${lo}～${hi}月`)});
  });
  periods.push({label:'現在',kind:'now',era:'',year:'',month:''});
  const np=periods.length;
  mergeOK.forEach(e=>{const s=nodes.get(e.src),d=nodes.get(e.dst);e.k=kOf.get(e.dt.y);
    d.absorbs.push({src:e.src,k:e.k,dt:e.dt});
    if(!s.closedInto||dkey(e.dt)<dkey(s.closedInto.dt))s.closedInto={dst:e.dst,k:e.k,dt:e.dt}});
  splitOK.forEach(e=>{const p=nodes.get(e.parent),c=nodes.get(e.child);e.k=kOf.get(e.dt.y);
    p.children.push({child:e.child,k:e.k,dt:e.dt});
    if(!c.createdBy||dkey(e.dt)<dkey(c.createdBy.dt))c.createdBy={parent:e.parent,k:e.k,dt:e.dt}});
  // 地目
  nodes.forEach(n=>{
    const u=[];n.uses.forEach(t=>{if(u[u.length-1]!==t)u.push(t)});
    n.use=u.length>1&&!u.some(t=>/から|→/.test(t))?u.join('から'):(u.length>1?u[u.length-1]:(u[0]||''));
    n.present=n.hasSheet&&!n.closedInto;
    n.hasLane=n.hasSheet?(n.present||n.absorbs.length>0||n.children.length>0):(n.absorbs.length>0||n.children.length>0);
    if(n.createdBy&&(n.closedInto||n.present)&&n.hasSheet)n.hasLane=true;
  });
  // --- 6. 配置(行) ---
  nodes.forEach(n=>{
    n.pp=null;n.pk=null;
    if(n.createdBy&&nodes.has(n.createdBy.parent)&&!(n.absorbs.length>0&&n.hasSheet)){n.pp=n.createdBy.parent;n.pk='child'}
    else if(!n.createdBy&&n.closedInto&&nodes.has(n.closedInto.dst)){n.pp=n.closedInto.dst;n.pk='src'}
  });
  nodes.forEach(n=>{const seen=new Set([n.id]);let c=n;while(c.pp){if(seen.has(c.pp)){n.pp=null;n.pk=null;break}seen.add(c.pp);c=nodes.get(c.pp)}});
  const kids=new Map();nodes.forEach(n=>kids.set(n.id,{src:[],child:[]}));
  nodes.forEach(n=>{if(n.pp)kids.get(n.pp)[n.pk].push(n)});
  const sizeMemo=new Map();
  const size=n=>{if(sizeMemo.has(n.id))return sizeMemo.get(n.id);let s=1;const k=kids.get(n.id);k.src.forEach(c=>s+=size(c));k.child.forEach(c=>s+=size(c));sizeMemo.set(n.id,s);return s};
  const stubLike=n=>!n.hasLane;
  const roots=[...nodes.values()].filter(n=>!n.pp).sort((a,b)=>cmpNo(a.id,b.id));
  const placed=new Set();
  const groupsOf=(n,kind)=>{
    // 同じイベント(期間k)のスタブは1グループにまとめる
    const list=kids.get(n.id)[kind];
    const stubs=new Map(),lanes=[];
    list.forEach(c=>{
      const k=kind==='src'?c.closedInto.k:c.createdBy.k;
      if(stubLike(c)&&kids.get(c.id).src.length===0&&kids.get(c.id).child.length===0){if(!stubs.has(k))stubs.set(k,[]);stubs.get(k).push(c)}
      else lanes.push({kind:'lane',node:c,k,size:size(c)});
    });
    const out=lanes.slice();
    stubs.forEach((arr,k)=>{arr.sort((a,b)=>cmpNo(a.id,b.id));out.push({kind:'stubs',nodes:arr,k,size:arr.length})});
    return out;
  };
  // 同じイベントでまとまるスタブ群を、正方形に近い格子に並べる
  const Wc=Math.max(3*np-1,MINW);
  const gridPlace=(g,top,kind)=>{
    const n=g.nodes.length,k=g.k;
    let maxC;
    if(kind==='src'){const ex=3*(k-1)+1;maxC=Math.floor(ex/2)+1}
    else{const cx=3*k+2;maxC=Math.floor((Wc-2-cx)/2)+1}
    maxC=Math.max(1,maxC);
    const cols=Math.max(1,Math.min(Math.ceil(Math.sqrt(n)),maxC)),rows=Math.ceil(n/cols);
    g.nodes.forEach((s,i)=>{
      const r=Math.floor(i/cols),c=i%cols,m=Math.min(cols,n-r*cols);
      s.row=top+r;s.xoff=kind==='src'?-2*(m-1-c):2*c;s.noUse=c>0;placed.add(s.id);
    });
    g.lastRow=top+rows-1;
    return top+rows+1;
  };
  const rowOf=new Map();
  const place=(n,top)=>{
    placed.add(n.id);
    const sg=groupsOf(n,'src').sort((a,b)=>b.size-a.size||a.k-b.k||cmpNo((a.node||a.nodes[0]).id,(b.node||b.nodes[0]).id));
    sg.forEach(g=>{
      if(g.kind==='stubs'){top=gridPlace(g,top,'src')}
      else top=place(g.node,top);
    });
    n.row=top;top+=1;
    if(n.hasLane)top+=2;
    const cg=groupsOf(n,'child').sort((a,b)=>a.size-b.size||(a.kind==='stubs'?-1:1)-(b.kind==='stubs'?-1:1)||b.k-a.k||cmpNo((a.node||a.nodes[0]).id,(b.node||b.nodes[0]).id));
    n._cg=cg;n._sg=sg;
    cg.forEach(g=>{
      if(g.kind==='stubs'){top=gridPlace(g,top,'child')}
      else top=place(g.node,top);
    });
    return top;
  };
  let top=HDR;
  roots.forEach(r=>{if(!placed.has(r.id))top=place(r,top)});
  // --- 7. 部品の生成 ---
  const out={title:guessTitle(addrs.length?addrs:prefix),periods,boxes:[],rels:[],owners:[],lines:[],arrows:[],texts:[],groups:null};
  const pd=x=>{const p=Math.floor(x/3+1e-9);return [p,Math.round((x-3*p)*1000)/1000]};
  const addBox=(n,x,y,target,withUse,withMemo)=>{
    const [p,dx]=pd(x);
    const b={no:n.label,use:(withUse&&!n.noUse)?n.use:'',p,dx,y,target:!!target};
    if(n.addr)b.addr=n.addr;          // この地番の所在(地番ごとに1つ)
    if(withMemo){const mm=[];if(n.excl)mm.push('除外');n.memo.filter(t=>/^(欠番再開|B1の地番|地番が重複)/.test(t)).forEach(t=>mm.push(t));if(!n.hasSheet&&!/\(旧\)$/.test(n.id))mm.push('シートなし');if(mm.length)b.memo=mm.join('・')}
    out.boxes.push(b);return b;
  };
  const addLine=(y,x1,x2)=>{if(x2<=x1)return;const [p1,d1]=pd(x1),[p2,d2]=pd(x2);out.lines.push({y,p1,dx1:d1,p2,dx2:d2})};
  const addArrow=(type,x1,y1,x2,y2)=>{const [p1,d1]=pd(x1),[p2,d2]=pd(x2);out.arrows.push({type,p1,dx1:d1,y1,p2,dx2:d2,y2,far:''})};
  const addRel=(text,x,y)=>{const [p,dx]=pd(Math.max(0,x));out.rels.push({text,p,dx,y})};
  const presentX=3*(np-1);
  const curYear=(new Date()).getFullYear();
  const periodYear=k=>k===np-1?curYear:years[k-1];
  nodes.forEach(n=>{
    if(n.row==null)return;
    const r=n.row,ly=r+1;
    const firstBox=[];
    const cx=n.createdBy&&kOf.has(n.createdBy.dt.y)?3*n.createdBy.k+2:null;
    const ex=n.closedInto?3*(n.closedInto.k-1)+1:null;
    let useShown=false;
    if(cx!=null){addBox(n,cx+(n.xoff||0),r,false,true,true);useShown=true}
    if(ex!=null){addBox(n,ex+(n.xoff||0),r,false,!useShown,cx==null);useShown=true}
    if(n.present){addBox(n,presentX,r,true,!useShown,cx==null&&ex==null)}
    else if(!n.hasSheet&&n.hasLane&&ex==null){addBox(n,presentX,r,false,false,true)}
    else if(cx==null&&ex==null){addBox(n,presentX,r,false,!useShown,true)}
    if(n.hasLane){
      const xs=cx!=null?cx+2:0;
      const xe=n.present||(!n.hasSheet&&ex==null)?presentX:(ex!=null?ex:presentX);
      addLine(ly,xs,xe);
      // 所有者
      const ow=n.owners.slice();
      if(ow.length&&n.hasSheet){
        const hiMax=(n.present||ex==null)?Wc-3:Math.max(xs,ex-3);
        const nextEvK=row=>{const e=n.evRows.find(v=>v.i>row);return e&&kOf.has(e.y)?kOf.get(e.y):null};
        const relXs=(n._cg||[]).map(g=>3*g.k);
        let prev=-1e9;const xsArr=[];
        ow.forEach(o=>{
          let want;
          if(o.dt){
            let bk=1,bd=1e9;
            for(let k=1;k<np;k++){const yy=periodYear(k);if(yy==null)continue;const dd=Math.abs(o.dt.y-yy);if(dd<bd){bd=dd;bk=k}}
            want=Math.max(3*bk,xs);
          }else if(o.first)want=xs;                 // 日付なしで最初の所有者 → 最初(左端)のボックスに付く
          else{const k=nextEvK(o.row);want=k!=null?Math.max(3*k,xs):hiMax}   // 次に時系列で出てくるボックスに付く
          let x=Math.max(want,prev+3);
          for(let g=0;g<4;g++){const rx=relXs.find(r=>x<r+1.6&&x+3>r);if(rx==null)break;x=rx+1.6}   // 「分筆」ラベルと重なるときは所有者をずらす
          xsArr.push(x);prev=x;
        });
        for(let i=xsArr.length-1;i>=0;i--){const mx=i===xsArr.length-1?hiMax:xsArr[i+1]-3;if(xsArr[i]>mx)xsArr[i]=mx}
        ow.forEach((o,i)=>{
          if(xsArr[i]<0)return;          // 左に入りきらない古い所有者のみ省く
          const [p,dx]=pd(xsArr[i]);
          out.owners.push(o.dt?{text:o.name,dt:o.dt,p,dx,y:ly,w:3}:{text:o.name,plain:true,p,dx,y:ly,w:3});
        });
      }
    }
    // 分筆(親→子)
    const groupsC=n._cg||[];
    groupsC.forEach(g=>{
      const k=g.k,tx=3*k+1;
      const hy=g.kind==='stubs'?g.nodes[0].row:g.node.row;
      addArrow('split',tx,ly,tx+1,hy);
      addRel('分筆',3*k,ly);
    });
    // 合筆(元→この地番)
    (n._sg||[]).forEach(g=>{
      const k=g.k;
      const ty=g.kind==='stubs'?g.lastRow+1:g.node.row+1;
      addArrow('merge',3*k,ty,3*k+1,ly);
      addRel('合筆',3*k-1,ty);
    });
  });
  // 親と別枠で置いた子(分筆元が別の場所にある): 遠方の分筆矢印
  nodes.forEach(n=>{
    if(n.row==null||!n.createdBy||n.pp===n.createdBy.parent)return;
    const p=nodes.get(n.createdBy.parent);if(!p||p.row==null)return;
    const k=n.createdBy.k;
    addArrow('split',3*k+1,p.row+1,3*k+2,n.row);addRel('分筆',3*k,p.row+1);
  });
  // 合筆の矢印のうち、元が別の場所に置かれているもの(例: 分筆で生じた地番が別の系統へ合筆)
  nodes.forEach(n=>{
    if(n.row==null||!n.closedInto)return;
    if(n.pp===n.closedInto.dst&&n.pk==='src')return;
    const d=nodes.get(n.closedInto.dst);if(!d||d.row==null)return;
    const k=n.closedInto.k;
    addArrow('merge',3*k,n.row+1,3*k+1,d.row+1);addRel('合筆',3*k-1,n.row+1);
  });
  info.nodes=nodes.size;info.periods=years.length;info.rows=top-HDR;
  return {data:out,warn,info};
}

let D=null,S=null;

function prep(){
  const np=D.periods.length;
  const L={np,Wd:Math.max(3*np-1,MINW)*CW,maxY:HDR+2};
  D.boxes.forEach(b=>{b._x=xOf(b,'p','dx');b._y=num(b.y);L.maxY=Math.max(L.maxY,b._y+1)});
  D.rels.forEach(r=>{r._x=xOf(r,'p','dx');r._y=num(r.y);L.maxY=Math.max(L.maxY,r._y+1)});
  D.owners.forEach(o=>{
    o._x=xOf(o,'p','dx');o._y=num(o.y);o._lines=ownerLines(o);
    o._h=(o._lines.length*S['own.fs']*PT*1.22+4)/RH;
    L.maxY=Math.max(L.maxY,o._y+o._h);
  });
  D.lines.forEach(l=>{l._x1=xOf(l,'p1','dx1');l._x2=xOf(l,'p2','dx2');l._y=num(l.y);L.maxY=Math.max(L.maxY,l._y+0.2)});
  (D.texts||[]).forEach(t=>{t._x=xOf(t,'p','dx');t._y=num(t.y);L.maxY=Math.max(L.maxY,t._y+1)});
  D.arrows.forEach(a=>{
    a._x1=xOf(a,'p1','dx1');a._x2=xOf(a,'p2','dx2');a._y1=num(a.y1);a._y2=num(a.y2);
    L.maxY=Math.max(L.maxY,a._y1+0.3,a._y2+0.3);
  });
  L.maxY=Math.ceil(L.maxY+0.5);
  return L;
}

