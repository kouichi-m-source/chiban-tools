/* ---- グループタブ ---- */
let dragFrom=-1;
function groupsHtml(){
  const L=prep();const G=getGroups(L);
  const far=D.arrows.filter(isFar).length;
  let h=`<p class="note">分筆・合筆でつながる数行を1つのグループとして扱います。ドラッグか「↑↓」で入れ替えると、中の地番・所有権者・線と、他のグループへ伸びる遠方の矢印がいっしょに動き、矢印は行き先に付いたままになります。印刷のページ区切りはグループの切れ目に入ります(1ページに収まらない大きなグループだけは途中で切れます)。</p>
  <div class="tools"><button id="gauto">自動で作り直す</button>
  <label>遠方とみなす行数 <input type="number" id="gnear" min="1" max="99" value="${esc(S.nearRows)}" style="width:60px"></label></div>
  <p class="note">状態: ${D.groups&&D.groups.length?'<b>手動</b>(区切りを保存済み)':'<b>自動</b>(データから毎回計算)'} ／ 遠方の矢印 ${far} 本(矢印 ${D.arrows.length} 本)<br>始点と終点の行の差がこの行数より大きい矢印を遠方とみなし、グループ分けでは無視します。矢印ごとの指定は「データ」タブの矢印の表の「遠方」列で変えられます。</p>`;
  if(!G.length||(!D.boxes.length&&!D.owners.length))return h+'<p class="note">データを入れるとグループが表示されます。</p>';
  h+=`<div id="glist">`;
  G.forEach((g,i)=>{
    h+=`<div class="grow" draggable="true" data-g="${i}"><span class="hd" title="ドラッグで入れ替え">☰</span><span class="gi">${i+1}</span>
      <input data-gname="${i}" value="${esc(g.name)}" placeholder="${esc(g.label)}"><span class="gr">${g.a}〜${g.b-1}行</span>
      <button class="sm" data-gup="${i}" ${i===0?'disabled':''}>↑</button><button class="sm" data-gdn="${i}" ${i===G.length-1?'disabled':''}>↓</button>
      <button class="sm" data-gmg="${i}" title="次のグループと1つにする" ${i===G.length-1?'disabled':''}>結合</button></div>`;
  });
  h+=`</div><div class="tools"><label>行 <input type="number" id="gsprow" style="width:70px"></label><button id="gspl">この行でグループを分ける</button></div>`;
  return h;
}
function bindGroups(){
  const $=id=>PDOC.getElementById(id);
  const redraw=()=>{drawPanel();refresh()};
  $('gauto').onclick=()=>{S.nearRows=num($('gnear').value,8);D.groups=null;redraw()};
  $('gnear').onchange=e=>{S.nearRows=num(e.target.value,8);redraw()};
  const rows=[...PDOC.querySelectorAll('#glist .grow')];
  rows.forEach(r=>{
    const i=+r.dataset.g;
    r.onmouseenter=()=>{S.__hl=i;render()};
    r.onmouseleave=()=>{S.__hl=-1;render()};
    r.ondragstart=e=>{dragFrom=i;r.classList.add('drag');if(e.dataTransfer){e.dataTransfer.effectAllowed='move';try{e.dataTransfer.setData('text/plain',String(i))}catch(x){}}};
    r.ondragend=()=>{dragFrom=-1;rows.forEach(x=>x.classList.remove('drag','over'))};
    r.ondragover=e=>{if(dragFrom<0)return;e.preventDefault();rows.forEach(x=>x.classList.toggle('over',x===r&&i!==dragFrom))};
    r.ondrop=e=>{e.preventDefault();const f=dragFrom;dragFrom=-1;S.__hl=-1;if(f>=0&&f!==i){moveGroup(f,i);redraw()}};
  });
  PDOC.querySelectorAll('[data-gup]').forEach(b=>b.onclick=()=>{moveGroup(+b.dataset.gup,+b.dataset.gup-1);redraw()});
  PDOC.querySelectorAll('[data-gdn]').forEach(b=>b.onclick=()=>{moveGroup(+b.dataset.gdn,+b.dataset.gdn+1);redraw()});
  PDOC.querySelectorAll('[data-gmg]').forEach(b=>b.onclick=()=>{mergeGroup(+b.dataset.gmg);redraw()});
  PDOC.querySelectorAll('[data-gname]').forEach(el=>el.onchange=()=>{
    const L=prep();const G=getGroups(L);
    if(!D.groups||!D.groups.length)D.groups=G.map(g=>({a:g.a,name:g.name}));
    D.groups[+el.dataset.gname].name=el.value.trim();refresh();
  });
  $('gspl').onclick=()=>{if(!splitGroup($('gsprow').value)){palert('グループの途中の行(先頭の行は除く)を指定してください');return}redraw()};
}

