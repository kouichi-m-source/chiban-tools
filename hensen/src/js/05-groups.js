/* ===================== グループ ===================== */
function ownerRows(a){
  // 矢印の両端が属する行: 始点=下辺の線(行-1)、終点=合筆は下辺(行-1)・分筆は上辺(行)
  const t=Math.ceil(num(a.y1))-1;
  const h=(a.type==='split')?Math.floor(num(a.y2)):Math.ceil(num(a.y2))-1;
  return [t,h];
}
function isFar(a){
  if(a.far==='far')return true;
  if(a.far==='near')return false;
  const r=ownerRows(a);
  return Math.abs(r[1]-r[0])>num(S.nearRows,8);
}
function autoCuts(){
  const cov=new Set();
  const add=(a,b)=>{for(let r=Math.floor(a);r<=Math.floor(b);r++)cov.add(r)};
  D.boxes.forEach(b=>add(b._y,b._y));
  D.rels.forEach(r=>add(r._y,r._y));
  (D.texts||[]).forEach(t=>add(t._y,t._y));
  D.owners.forEach(o=>add(o._y,o._y));
  D.lines.forEach(l=>add(l._y-1,l._y));
  D.arrows.forEach(a=>{if(!isFar(a)){const r=ownerRows(a);add(Math.min(r[0],r[1]),Math.max(r[0],r[1]))}});
  const rows=[...cov].filter(r=>r>=HDR).sort((x,y)=>x-y);
  const cuts=[HDR];let prev=null;
  rows.forEach(r=>{if(prev!==null&&r>prev+1)cuts.push(r);prev=r});
  return cuts;
}
function autoName(g,L,i){
  const cur=3*(L.np-1)-0.01;
  const inG=D.boxes.filter(b=>b._y>=g.a&&b._y<g.b&&b.no).sort((p,q)=>p._y-q._y||p._x-q._x);
  const now=inG.filter(b=>b._x>=cur).map(b=>b.no);
  const names=now.length?now:inG.slice(0,1).map(b=>b.no);
  if(!names.length)return 'グループ'+(i+1);
  const u=[...new Set(names)];
  return u.slice(0,2).join('・')+(u.length>2?' ほか':'');
}
function getGroups(L){
  const stored=!!(D.groups&&D.groups.length);
  let cuts,names=[];
  if(stored){
    const g=D.groups.map(x=>({a:num(x.a),name:x.name||''})).sort((p,q)=>p.a-q.a);
    g[0].a=HDR;
    const seen=new Set();const gg=[];
    g.forEach(x=>{if(!seen.has(x.a)){seen.add(x.a);gg.push(x)}});
    cuts=gg.map(x=>x.a);names=gg.map(x=>x.name);
  }else cuts=autoCuts();
  const G=cuts.map((a,i)=>({a,b:i+1<cuts.length?cuts[i+1]:Math.max(L.maxY,a+1),name:names[i]||'',stored}));
  G.forEach((g,i)=>{g.label=g.name||autoName(g,L,i)});
  return G;
}
function gIdx(G,r){let k=0;for(let i=0;i<G.length;i++){if(r>=G[i].a)k=i;else break}return k}
function applyOrder(order){
  const L=prep();const G=getGroups(L);
  let pos=G[0].a;const delta=new Array(G.length),starts=[];
  order.forEach(gi=>{delta[gi]=pos-G[gi].a;starts.push(pos);pos+=G[gi].b-G[gi].a});
  const dy=r=>delta[gIdx(G,r)];
  D.boxes.forEach(b=>{b.y=num(b.y)+dy(Math.floor(num(b.y)))});
  D.rels.forEach(b=>{b.y=num(b.y)+dy(Math.floor(num(b.y)))});
  (D.texts||[]).forEach(b=>{b.y=num(b.y)+dy(Math.floor(num(b.y)))});
  D.owners.forEach(b=>{b.y=num(b.y)+dy(Math.floor(num(b.y)))});
  D.lines.forEach(l=>{l.y=num(l.y)+dy(Math.ceil(num(l.y))-1)});
  D.arrows.forEach(a=>{const r=ownerRows(a);a.y1=num(a.y1)+dy(r[0]);a.y2=num(a.y2)+dy(r[1])});
  D.groups=order.map((gi,i)=>({a:starts[i],name:G[gi].name}));
}
function moveGroup(from,to){
  const L=prep();const n=getGroups(L).length;
  if(from===to||from<0||to<0||from>=n||to>=n)return;
  const order=[...Array(n).keys()];order.splice(from,1);order.splice(to,0,from);
  applyOrder(order);
}
function mergeGroup(i){
  const L=prep();const G=getGroups(L);
  if(i<0||i+1>=G.length)return;
  D.groups=G.filter((g,k)=>k!==i+1).map(g=>({a:g.a,name:g.name}));
}
function splitGroup(row){
  const L=prep();const G=getGroups(L);
  const r=Math.floor(num(row,-1));
  const gi=G.findIndex(g=>r>g.a&&r<g.b);
  if(gi<0)return false;
  const arr=G.map(g=>({a:g.a,name:g.name}));
  arr.splice(gi+1,0,{a:r,name:''});
  D.groups=arr;return true;
}
function endName(a,end){
  const ex=end==='from'?a.from:a.to;
  if(ex)return ex;
  const x=end==='from'?a._x1:a._x2,y=end==='from'?a._y1:a._y2;
  const top=(end==='to'&&a.type==='split');
  let best=null,bd=1e9;
  D.boxes.forEach(b=>{
    const ey=top?b._y:b._y+1;
    if(Math.abs(ey-y)>0.01)return;
    const dx=x<b._x?b._x-x:(x>b._x+2?x-(b._x+2):0);
    if(dx<bd){bd=dx;best=b}
  });
  return best?best.no:'?';
}

/* ページ分割 */
function planPages(L){
  const P=PAPERS[S.paper]||PAPERS.a4p;
  const m=num(S.margin,10);
  const Wc=P.w-2*m,Hc=P.h-2*m-4; // 下部4mmはページ番号用
  const bodyRows=L.maxY-HDR;
  let k;
  const kFit=Wc/((L.Wd+2*PAD)*MMPX);
  if(S.scaleMode==='one'){
    k=Math.min(kFit,Hc/((HDR+bodyRows)*RH*MMPX));
  }else if(S.scaleMode==='pct'){
    k=Math.max(0.05,num(S.pct,100)/100);
  }else{
    k=Math.min(kFit,num(S.maxPct,200)/100);
  }
  const rowMm=RH*MMPX*k;
  const cap=Math.max(4,Math.floor((Hc-HDR*rowMm)/rowMm));
  // 要素が跨ぐ行(ここでは切らない)
  const cross=new Set();
  const mark=(a,b)=>{for(let y=Math.floor(a)+1;y<b-0.001;y++)cross.add(y)};
  D.boxes.forEach(b=>mark(b._y,b._y+1));
  D.rels.forEach(r=>mark(r._y,r._y+1));
  (D.texts||[]).forEach(t=>mark(t._y,t._y+1));
  D.owners.forEach(o=>mark(o._y,o._y+o._h));
  const pages=[];
  const G=getGroups(L);
  const starts=new Set(G.map(g=>g.a));
  const manual=String(S.breaks||'').split(/[,\s、]+/).map(Number).filter(n=>n>HDR&&n<L.maxY).sort((a,b)=>a-b);
  if(S.scaleMode==='one'){
    pages.push({y0:HDR,y1:L.maxY});
  }else if(manual.length){
    let s=HDR;
    manual.concat([L.maxY]).forEach(b=>{if(b>s){pages.push({y0:s,y1:b});s=b}});
  }else{
    let s=HDR;
    while(s<L.maxY){
      let e=s+cap;
      if(e>=L.maxY){e=L.maxY}
      else{
        let b=null;
        for(let y=e;y>s;y--){if(starts.has(y)){b=y;break}}   // グループの切れ目を優先
        if(b===null){for(let y=e;y>=s+Math.floor(cap*0.5);y--){if(!cross.has(y)){b=y;break}}} // 大きすぎるグループだけ途中で切る
        if(b!==null)e=b;
      }
      pages.push({y0:s,y1:e});s=e;
    }
  }
  const pageOfRow=r=>{for(let j=0;j<pages.length;j++){if(r<pages[j].y1)return j}return pages.length-1};
  D.arrows.forEach(a=>{const r=ownerRows(a);a._pt=pageOfRow(r[0]);a._ph=pageOfRow(r[1])});
  return {P,m,k,pages,Wc,Hc,G};
}

const isRound=()=>S['design.style']!=='excel';
// 丸いデザインでは、合筆の矢印は消える側ボックスの右辺中央から出し、分筆の矢印は新設ボックスの左辺中央へ入れる
// 時間軸の線(系統線)も、丸いデザインではボックスの高さの中央を通してボックスの左右の辺につなぐ
const laneOff=()=>isRound()?-0.5:0;
const fam=k=>esc(S[k]||S.font);
const tailY=a=>isRound()?a._y1-0.5:a._y1;
const headY=a=>isRound()?(a.type==='split'?a._y2+0.5:a._y2-0.5):a._y2;
// 図の要素とデータ行の対応(data-e="表:行番号"、文字は data-f=列名)。右クリックで選択、ダブルクリックで文字修正に使う
const hitLine=(x1,y1,x2,y2,key)=>`<line class="hit" data-e="${key}" x1="${f2(x1)}" y1="${f2(y1)}" x2="${f2(x2)}" y2="${f2(y2)}" stroke="rgba(0,0,0,0)" stroke-width="10"/>`;
function arrowSvg(a,sfx,y0,y1){
  const col=S[a.type==='split'?'split.color':'merge.color'];
  const sw=S[a.type==='split'?'split.sw':'merge.sw']*PT;
  const id=(a.type==='split'?'hs':'hm')+sfx;
  return `<line x1="${f2(a._x1*CW)}" y1="${f2(tailY(a)*RH)}" x2="${f2(a._x2*CW)}" y2="${f2(headY(a)*RH)}" stroke="${col}" stroke-width="${f2(sw)}" marker-end="url(#${id})"/>`;
}
function defsSvg(sfx){
  const mk=(id,col)=>`<marker id="${id}${sfx}" viewBox="0 0 10 10" refX="9.5" refY="5" markerUnits="strokeWidth" markerWidth="4.2" markerHeight="4.2" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="${col}"/></marker>`;
  return `<defs>${mk('hm',S['merge.color'])}${mk('hs',S['split.color'])}</defs>`;
}

function bodySvg(L,y0,y1,sfx,hl,pi){
  const o=[];
  const ff=esc(S.font);
  if(hl){const a=Math.max(hl.a,y0),b=Math.min(hl.b,y1);
    if(b>a)o.push(`<rect class="gl" x="${-PAD}" y="${f2(a*RH)}" width="${L.Wd+2*PAD}" height="${f2((b-a)*RH)}" fill="#ffd400" fill-opacity="0.28"/>`);}
  // 期間の中央線
  if(S['grid.show']){
    for(let k=0;k<L.np;k++){
      const x=(3*k+1)*CW;
      o.push(`<line x1="${x}" y1="${f2(y0*RH)}" x2="${x}" y2="${f2(y1*RH)}" stroke="${S['grid.color']}" stroke-width="${f2(S['grid.sw']*PT)}" stroke-dasharray="${S['grid.dash']}"/>`);
    }
  }
  // 系統線
  D.lines.forEach((l,li)=>{
    if(l._y<=y0||l._y>y1)return;
    o.push(`<line x1="${f2(l._x1*CW)}" y1="${f2((l._y+laneOff())*RH)}" x2="${f2(l._x2*CW)}" y2="${f2((l._y+laneOff())*RH)}" stroke="${S['lane.color']}" stroke-width="${f2(S['lane.sw']*PT)}"/>`);
    o.push(hitLine(l._x1*CW,(l._y+laneOff())*RH,l._x2*CW,(l._y+laneOff())*RH,'lines:'+li));
  });
  // 矢印
  D.arrows.forEach((a,ai)=>{
    if(S['cont.show']&&a._pt!==a._ph)return;   // ページをまたぐ矢印は、端の近くに短く描く(行き先タグ)
    if(Math.max(a._y1,a._y2)<y0-1||Math.min(a._y1,a._y2)>y1+1)return;
    o.push(arrowSvg(a,sfx,y0,y1));
    o.push(hitLine(a._x1*CW,tailY(a)*RH,a._x2*CW,headY(a)*RH,'arrows:'+ai));
  });
  // ラベル・所有権者
  D.rels.forEach((r,ri)=>{
    if(r._y+1<y0||r._y>y1)return;
    o.push(`<text data-e="rels:${ri}" data-f="text" x="${f2(r._x*CW+2)}" y="${f2((r._y+1+(isRound()&&/分筆/.test(r.text)?-0.5:0))*RH-3)}" font-size="${f2(S['rel.fs']*PT)}" fill="${S['rel.color']}" font-family="${fam('rel.font')}">${esc(r.text)}</text>`);
  });
  D.owners.forEach((w,wi)=>{
    if(w._y+w._h<y0||w._y>y1)return;
    const fs=S['own.fs']*PT;
    // 丸いデザイン: 系統線が上に移った分、所有者の文字も線のすぐ下へ寄せる(ボックスの真下に重なるものはそのまま)
    const hitBox=D.boxes.some(b=>Math.abs(b._y-(w._y-1))<0.01&&w._x<b._x+2&&w._x+num(w.w,3)>b._x);
    const oy=(isRound()&&!hitBox)?-0.5:0;
    const tx=w._lines.map((t,i)=>`<tspan x="${f2(w._x*CW+2.5)}" y="${f2((w._y+oy)*RH+3+fs*0.92+i*fs*1.22)}">${esc(t)}</tspan>`).join('');
    o.push(`<text data-e="owners:${wi}" data-f="text" font-size="${f2(fs)}" fill="${S['own.color']}" font-family="${fam('own.font')}">${tx}</text>`);
  });
  // 自由文字(文字・枠・線。線は図の左端から右端まで)
  (D.texts||[]).forEach((t,ti)=>{
    if(t._y+1<=y0||t._y>=y1)return;
    const fs=((t.fs===''||t.fs==null)?num(S['txt.fs'],11):num(t.fs,11))*PT,ys=t._y*RH,col=S['txt.color']||'#000000',lcol=S['txt.stroke']||'#000000';
    let tw=0;for(const ch of String(t.text||''))tw+=charW(ch,fs);
    const x=t._x*CW,pad=t.frame?6:3,w=Math.max(18,tw+pad*2);
    if(t.line){const uy=f2(t.line==='top'?t._y*RH+0.5:t.line==='mid'?(t._y+0.5)*RH:(t._y+1)*RH-0.5);o.push(`<line x1="${-PAD}" y1="${uy}" x2="${f2(L.Wd+PAD)}" y2="${uy}" stroke="${lcol}" stroke-width="${f2(num(S['txt.sw'],0.75)*PT)}"/>`)}
    o.push(`<rect data-e="texts:${ti}" x="${f2(x)}" y="${f2(ys+1)}" width="${f2(w)}" height="${f2(RH-2)}" rx="${t.frame&&isRound()?5:0}" fill="${t.frame?'#FFFFFF':'transparent'}" fill-opacity="${t.frame?1:0}" stroke="${t.frame?lcol:'none'}" stroke-width="${f2(num(S['txt.sw'],0.75)*PT)}"/>`);
    o.push(`<text data-e="texts:${ti}" data-f="text" x="${f2(x+pad)}" y="${f2(ys+RH/2)}" dominant-baseline="central" font-size="${f2(fs)}" fill="${col}" font-family="${fam('txt.font')}">${esc(t.text)}</text>`);
  });
  // ボックス
  const badges=[];
  D.boxes.forEach((b,bi)=>{
    if(b._y+1<=y0||b._y>=y1)return;
    const t=!!b.target, pre=t?'tgt.':'box.';
    const x=b._x*CW,y=b._y*RH,w=2*CW,h=RH,sw=S[pre+'sw']*PT;
    const fl=!!(b.memo&&S['flag.show']);
    o.push(`<rect data-e="boxes:${bi}" x="${f2(x)}" y="${f2(y)}" width="${w}" height="${f2(h)}" rx="${isRound()?13:0}" fill="${fl&&!t?'#FFE9E9':S[pre+'fill']}" stroke="${fl?'#D40000':S[pre+'stroke']}" stroke-width="${f2(fl?Math.max(sw,1.6*PT):sw)}"/>`);
    let bfs=S[pre+'fs']*PT;{let bw=0;for(const ch of String(b.no))bw+=charW(ch,bfs);if(bw>w-(isRound()?14:6))bfs=bfs*(w-(isRound()?14:6))/bw}
    o.push(`<text data-e="boxes:${bi}" data-f="no" x="${f2(x+w/2)}" y="${f2(y+h/2)}" text-anchor="middle" dominant-baseline="central" font-size="${f2(bfs)}" fill="${S[pre+'text']}" font-family="${fam(pre+'font')}">${esc(b.no)}</text>`);
    if(fl){const bf=8*PT;let bw=8;for(const ch of String(b.memo))bw+=charW(ch,bf);
      badges.push(`<rect x="${f2(x)}" y="${f2(y-9)}" width="${f2(bw)}" height="13" rx="2" fill="#D40000"/><text data-e="boxes:${bi}" data-f="memo" x="${f2(x+4)}" y="${f2(y-2.5)}" dominant-baseline="central" font-size="${f2(bf)}" font-weight="bold" fill="#fff" font-family="${ff}">${esc(b.memo)}</text>`)}
    if(b.use){
      o.push(`<text data-e="boxes:${bi}" data-f="use" x="${f2(x-3)}" y="${f2(y+(isRound()?h/2-3:h-3))}" text-anchor="end" font-size="${f2(S['use.fs']*PT)}" fill="${S['use.color']}" font-family="${fam('use.font')}">${esc(b.use)}</text>`);
    }
  });
  o.push(badges.join(''));
  return o.join('');
}

function tagsSvg(L,plan,i){
  // ページをまたぐ矢印: 端の近く(系統線のそば)に短い矢印を描き、その先に行き先タグを付ける
  if(!S['cont.show'])return '';
  const pg=plan.pages[i];
  const fs=num(S['cont.fs'],7)*PT,ff=esc(S.font),th=fs*1.75;
  const pageOfRow=r=>{for(let j=0;j<plan.pages.length;j++){if(r<plan.pages[j].y1)return j+1}return plan.pages.length};
  const ph=(pg.y1-pg.y0)*RH;
  const stubMax=num(S['cont.len'],2.5)*RH;
  const items=[];
  D.arrows.forEach(a=>{
    if(a._pt===a._ph)return;
    const rows=ownerRows(a);
    const col=S[a.type==='split'?'split.color':'merge.color'];
    const sw=S[a.type==='split'?'split.sw':'merge.sw']*PT;
    [[0,a._pt,a._x1,tailY(a)],[1,a._ph,a._x2,headY(a)]].forEach(([isHead,pgi,px,py])=>{
      if(pgi!==i)return;
      const text=isHead?`← ${endName(a,'from')}から(${pageOfRow(rows[0])}枚目)`:`→ ${endName(a,'to')}(${pageOfRow(rows[1])}枚目)`;
      items.push({isHead,Px:px*CW,Py:(py-pg.y0)*RH,col,sw,text,type:a.type});
    });
  });
  const o=[],placed=[],W=L.Wd;
  const UX=0.45,UY=0.893;   // 通常の矢印と同じ「右下向き」(合筆・分筆とも)。左右逆(左下向き)も可
  items.sort((p,q)=>p.Py-q.Py||p.Px-q.Px);
  const arrows=[],tagsOut=[];
  items.forEach(it=>{
    let tw=0;for(const ch of it.text)tw+=charW(ch,fs);tw+=10;
    const clash=(x,y)=>placed.some(r=>x<r.x+r.w+2&&x+tw>r.x-2&&y-th/2<r.y+th/2+2&&y+th/2>r.y-th/2-2)||
      D.boxes.some(b=>{const bx=b._x*CW,by=(b._y-pg.y0)*RH;return x<bx+2*CW&&x+tw>bx&&y-th/2<by+RH&&y+th/2>by});
    const roomLen=((it.isHead?it.Py:ph-it.Py)-th/2-2)/UY;
    const base=Math.max(th/2/UY+4,Math.min(stubMax,roomLen));
    const eval1=(sg,len)=>{
      const dx=sg*UX*len,dy=UY*len;
      const Fx=it.isHead?it.Px-dx:it.Px+dx, Fy=it.isHead?it.Py-dy:it.Py+dy;
      const left=Fx-tw/2;
      const oob=left<-PAD+1||left+tw>W+PAD-1;
      let hit=false;
      for(let s=0.12;s<=1.001&&!hit;s+=0.06){const sx=it.Px+(Fx-it.Px)*s,sy=it.Py+(Fy-it.Py)*s;
        hit=D.boxes.some(b=>{const bx=b._x*CW,by=(b._y-pg.y0)*RH;return sx>bx-1&&sx<bx+2*CW+1&&sy>by-1&&sy<by+RH+1})}
      return {Fx,Fy,left,y:Fy,bad:oob||hit||clash(left,Fy),oob};
    };
    // 矢印をなるべく短く、右下向き(←左上から)を優先し、だめなら逆向き(右上)を同じ長さで試す。長さは少しずつ延ばす
    let r=null,fb=null;
    const stepLen=(th+2)/UY;
    for(let len=base;len<=Math.max(base,roomLen)+0.1&&!r;len+=stepLen){
      for(const sg of [1,-1]){const e=eval1(sg,len);if(!fb)fb=e;if(!e.bad){r=e;break}}
    }
    if(!r){r=fb;const l=Math.max(-PAD+1,Math.min(W+PAD-1-tw,r.left));r.left=l}
    placed.push({x:r.left,y:r.y,w:tw});
    if(it.isHead)arrows.push(`<line x1="${f2(r.Fx)}" y1="${f2(r.Fy)}" x2="${f2(it.Px)}" y2="${f2(it.Py)}" stroke="${it.col}" stroke-width="${f2(it.sw)}" marker-end="url(#${it.type==='split'?'hs':'hm'}_h)"/>`);
    else arrows.push(`<line x1="${f2(it.Px)}" y1="${f2(it.Py)}" x2="${f2(r.Fx)}" y2="${f2(r.Fy)}" stroke="${it.col}" stroke-width="${f2(it.sw)}"/>`);
    tagsOut.push(`<rect x="${f2(r.left)}" y="${f2(r.y-th/2)}" width="${f2(tw)}" height="${f2(th)}" rx="3" fill="#fff" stroke="${it.col}" stroke-width="1.2"/>`);
    tagsOut.push(`<text x="${f2(r.left+5)}" y="${f2(r.y)}" dominant-baseline="central" font-size="${f2(fs)}" fill="${it.col}" font-family="${fam('cont.font')}">${esc(it.text)}</text>`);
  });
  return arrows.join('')+tagsOut.join('');
}

function headerSvg(L){
  const o=[];const ff=esc(S.font);
  const W=L.Wd,hs=S['hdr.sw']*PT;
  // 上部ブロック(タイトル枠・凡例枠)
  const topY=0.1*RH,maxH=2.9*RH;
  const cells=L.Wd/CW;
  const lfw=S['leg.show']?Math.min(num(S['leg.w'],15),cells-1)*CW:0;
  const lfh=Math.min(Math.max(num(S['leg.h'],2.6),1),2.9)*RH;
  const lfx=W-lfw-1;
  const tfh=Math.min(Math.max(num(S['ttl.h'],2.6),1),2.9)*RH;
  const autoW=(S['leg.show']?lfx-0.5*CW:W-2);
  const tfw=Math.max(CW*3,(num(S['ttl.w'],0)>0?Math.min(num(S['ttl.w'],0)*CW,W-2):autoW));
  const tpad=S['ttl.frame']?8:3;
  let tfs=S['title.fs']*PT;
  let tw=0;for(const ch of String(D.title))tw+=charW(ch,tfs);
  if(tw>tfw-2*tpad)tfs=tfs*(tfw-2*tpad)/tw;
  if(S['ttl.frame'])o.push(`<rect x="1" y="${f2(topY)}" width="${f2(tfw)}" height="${f2(tfh)}" fill="none" stroke="${S['ttl.stroke']}" stroke-width="${f2(S['ttl.sw']*PT)}"/>`);
  o.push(`<text x="${f2(1+tpad)}" y="${f2(topY+tfh/2)}" dominant-baseline="central" font-size="${f2(tfs)}" fill="${S['title.color']}" font-family="${fam('title.font')}">${esc(D.title)}</text>`);
  if(S['leg.show']){
    const fs=10*PT,lsw=f2(S['lane.sw']*PT);
    if(S['leg.frame'])o.push(`<rect x="${f2(lfx)}" y="${f2(topY)}" width="${f2(lfw)}" height="${f2(lfh)}" fill="none" stroke="${S['leg.stroke']}" stroke-width="${f2(S['leg.sw']*PT)}"/>`);
    const padx=Math.min(10,lfw*0.05),cw2=(lfw-2*padx)/2,symW=Math.min(CW*0.9,cw2*0.3);
    const ys=[topY+lfh*0.29,topY+lfh*0.71];
    const cx=[lfx+padx,lfx+padx+cw2];
    const T=(x,y,t)=>`<text x="${f2(x+symW+5)}" y="${f2(y)}" dominant-baseline="central" font-size="${fs}" fill="#000" font-family="${ff}">${t}</text>`;
    // 左列: 現存地番 / 時期・所有者   右列: 分筆 / 合筆
    o.push(`<rect x="${f2(cx[0])}" y="${f2(ys[0]-RH*0.3)}" width="${f2(symW)}" height="${f2(RH*0.6)}" rx="${isRound()?RH*0.3:0}" fill="${S['tgt.fill']}" stroke="${S['tgt.stroke']}" stroke-width="${f2(S['tgt.sw']*PT)}"/>`);
    o.push(T(cx[0],ys[0],'：現存地番'));
    o.push(`<line x1="${f2(cx[1])}" y1="${f2(ys[0]-RH*0.3)}" x2="${f2(cx[1]+symW)}" y2="${f2(ys[0]+RH*0.3)}" stroke="${S['split.color']}" stroke-width="${f2(S['split.sw']*PT)}" marker-end="url(#hs_h)"/>`);
    o.push(T(cx[1],ys[0],'：分筆'));
    o.push(`<line x1="${f2(cx[1])}" y1="${f2(ys[1]-RH*0.3)}" x2="${f2(cx[1]+symW)}" y2="${f2(ys[1]+RH*0.3)}" stroke="${S['merge.color']}" stroke-width="${f2(S['merge.sw']*PT)}" marker-end="url(#hm_h)"/>`);
    o.push(T(cx[1],ys[1],'：合筆'));
    const lw=Math.min(cw2*0.62,CW*3.2);
    o.push(`<line x1="${f2(cx[0])}" y1="${f2(ys[1]-RH*0.12)}" x2="${f2(cx[0]+lw)}" y2="${f2(ys[1]-RH*0.12)}" stroke="${S['lane.color']}" stroke-width="${lsw}"/>`);
    o.push(`<text x="${f2(cx[0]+1)}" y="${f2(ys[1]+RH*0.22)}" dominant-baseline="central" font-size="${f2(S['own.fs']*PT*0.9)}" fill="${S['own.color']}" font-family="${fam('own.font')}">時期・所有者</text>`);
  }
  // 年表の帯
  o.push(`<rect x="0" y="${3*RH}" width="${W}" height="${4*RH}" fill="${S['hdr.fill']}"/>`);
  o.push(`<line x1="0" y1="${3*RH}" x2="${W}" y2="${3*RH}" stroke="${S['hdr.stroke']}" stroke-width="${f2(S['hdr.sw']*PT)}"/>`);
  const fs=S['hdr.fs']*PT;
  D.periods.forEach((p,k)=>{
    const cx=(3*k+1)*CW;
    const edge=(k===0||k===L.np-1);
    const mid=(y,t)=>t?`<text x="${f2(cx)}" y="${f2(y*RH+RH/2)}" text-anchor="middle" dominant-baseline="central" font-size="${f2(fs)}" fill="${S['hdr.text']}" font-family="${fam('hdr.font')}">${esc(t)}</text>`:'';
    if(edge){o.push(mid(4,p.label||(k===0?'過去':'現在')))}
    else{
      o.push(mid(3,p.year),mid(4,p.era),mid(5,p.month));}
    // 目盛り
    o.push(`<line x1="${cx}" y1="${6*RH}" x2="${cx}" y2="${HDR*RH}" stroke="${S['hdr.stroke']}" stroke-width="${f2(hs)}"/>`);
  });
  o.push(`<line x1="0" y1="${7*RH}" x2="${W}" y2="${7*RH}" stroke="${S['hdr.stroke']}" stroke-width="${f2(hs)}"/>`);
  // 6行目: 縦の破線だけが入る空白行
  if(S['grid.show']){
    for(let k=0;k<L.np;k++){const x=(3*k+1)*CW;
      o.push(`<line x1="${x}" y1="${8*RH}" x2="${x}" y2="${HDR*RH}" stroke="${S['grid.color']}" stroke-width="${f2(S['grid.sw']*PT)}" stroke-dasharray="${S['grid.dash']}"/>`);}
  }
  return o.join('');
}

function pageSvg(L,plan,i){
  const pg=plan.pages[i],k=plan.k,sfx='_p'+i;
  const ny=pg.y1-pg.y0;
  const H=(HDR+ny)*RH,W2=L.Wd+2*PAD;
  const wmm=W2*k*MMPX,hmm=H*k*MMPX;
  const hl=(S.__hl!=null&&S.__hl>=0&&plan.G[S.__hl])?plan.G[S.__hl]:null;
  const defs=defsSvg(sfx)+defsSvg('_h');
  const body=`<svg x="${-PAD}" y="${f2(HDR*RH)}" width="${W2}" height="${f2(ny*RH)}" viewBox="${-PAD} ${f2(pg.y0*RH)} ${W2} ${f2(ny*RH)}" overflow="hidden">${bodySvg(L,pg.y0,pg.y1,sfx,hl,i)}</svg>`;
  const tags=`<g transform="translate(0 ${f2(HDR*RH)})">${tagsSvg(L,plan,i)}</g>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${f2(wmm)}mm" height="${f2(hmm)}mm" viewBox="${-PAD} 0 ${W2} ${f2(H)}">${defs}${headerSvg(L)}${body}${tags}</svg>`;
}

