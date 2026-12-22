/* ---- データタブ ---- */
const TABLES=[
  {id:'periods',name:'期間(横軸)',help:'左から順に並びます。先頭と末尾は「過去」「現在」の列です。空の年は自動では作られないので、出来事のある年だけを入れてください。',
   cols:[{k:'label',l:'端の表示'},{k:'year',l:'年'},{k:'era',l:'和暦'},{k:'month',l:'月'}],special:true},
  {id:'boxes',name:'地番ボックス',help:'期間=何番目の期間か(0が「過去」)、ずれ=期間の左端からのセル数、行=縦位置(1行=1、本体は9行目から)。',
   cols:[{k:'no',l:'地番'},{k:'use',l:'地目'},{k:'p',l:'期間',t:'int'},{k:'dx',l:'ずれ',t:'num'},{k:'y',l:'行',t:'num'},{k:'target',l:'現存(灰)',t:'bool'},{k:'memo',l:'注意'}]},
  {id:'rels',name:'合筆・分筆ラベル',help:'矢印のそばに置く「合筆」「分筆」などの文字です。',
   cols:[{k:'text',l:'文字'},{k:'p',l:'期間',t:'int'},{k:'dx',l:'ずれ',t:'num'},{k:'y',l:'行',t:'num'}]},
  {id:'owners',name:'所有権者・旧登記簿・土地台帳',help:'「1908年.大日本製糖㈱」のように「.」で区切ると、日付と名称を2段に分けます。地目変更や所有者移転などの項目もここに入れます。幅=セル数(文字が折り返されます)。',
   cols:[{k:'text',l:'時期.内容'},{k:'p',l:'期間',t:'int'},{k:'dx',l:'ずれ',t:'num'},{k:'y',l:'行',t:'num'},{k:'w',l:'幅',t:'num'}]},
  {id:'texts',name:'自由文字',help:'好きな文字を図に置きます(上の「文字を追加」を押して図をクリック、置いたあとは図の上でドラッグして動かせます)。枠=文字を四角で囲む、線=図の左端から右端まで、その行の上・中・下のどこかに引く、行確保=する→その行を空けるため、ほかの要素が1行下へずれます(しない→既存の線や地番の横に重ねて置けます)。',
   cols:[{k:'text',l:'文字'},{k:'fs',l:'サイズ',t:'num'},{k:'frame',l:'枠',t:'bool'},{k:'line',l:'線',t:'sel',opts:[['','なし'],['top','上'],['mid','中'],['bot','下']],parse:v=>/上|top/.test(v)?'top':/中|mid/.test(v)?'mid':/下|bot|true|1|○/.test(v)?'bot':''},{k:'reserve',l:'行確保',t:'bool'},{k:'p',l:'期間',t:'int'},{k:'dx',l:'ずれ',t:'num'},{k:'y',l:'行',t:'num'}]},
  {id:'lines',name:'系統線(横線)',help:'地番が存続している範囲を示す横線です。行は線の位置(行の境目)です。',
   cols:[{k:'y',l:'行',t:'num'},{k:'p1',l:'始点期間',t:'int'},{k:'dx1',l:'始点ずれ',t:'num'},{k:'p2',l:'終点期間',t:'int'},{k:'dx2',l:'終点ずれ',t:'num'}]},
  {id:'arrows',name:'矢印(分筆・合筆)',help:'種類は split(分筆) か merge(合筆)。始点から終点に向かって矢印の先が付きます。始点は下辺の線(行の境目)、終点は合筆なら下辺、分筆なら箱の上辺に置きます。「遠方」は、グループ分けで他のグループへ伸びる矢印かどうかの指定で、自動は始点と終点の行の差で判定します。始点名・終点名は行き先タグの表示で、空欄なら近くの地番名を使います。',
   cols:[{k:'type',l:'種類',t:'sel',opts:[['merge','合筆'],['split','分筆']],parse:v=>/split|分筆/.test(v)?'split':'merge'},{k:'p1',l:'始期間',t:'int'},{k:'dx1',l:'始ずれ',t:'num'},{k:'y1',l:'始行',t:'num'},{k:'p2',l:'終期間',t:'int'},{k:'dx2',l:'終ずれ',t:'num'},{k:'y2',l:'終行',t:'num'},
          {k:'far',l:'遠方',t:'sel',opts:[['','自動'],['far','遠方'],['near','近傍']],parse:v=>/far|遠/.test(v)?'far':(/near|近/.test(v)?'near':'')},
          {k:'from',l:'始点名'},{k:'to',l:'終点名'}]},
];
let tblNow='boxes';
function newRow(id){
  const np=D.periods.length;const my=Math.max(HDR+1,...D.boxes.map(b=>num(b.y)+2));
  switch(id){
    case 'periods':return {era:'',year:'',month:'',kind:'mid'};
    case 'boxes':return {no:'',use:'',p:np-1,dx:0,y:my,target:false};
    case 'rels':return {text:'合筆',p:1,dx:0,y:my};
    case 'owners':return {text:'',p:1,dx:0,y:my,w:3};
    case 'texts':return {text:'文字',fs:num(S['txt.fs'],11),frame:false,line:'',reserve:false,p:1,dx:0,y:my};
    case 'lines':return {y:my,p1:0,dx1:0,p2:np-1,dx2:0};
    case 'arrows':return {type:'merge',p1:1,dx1:0,y1:my,p2:2,dx2:0,y2:my+2,far:''};
  }
}
const DEFW={'boxes.memo':96,'arrows.type':84,'arrows.far':88,'periods.label':90};
// 幅は「入っている文字の長さ」から決める(列の見出しの右端をドラッグして変えた幅があれば、それを優先)
function autoColW(t,c){
  let px=0;
  D[t.id].forEach(r=>{const s=String(r[c.k]==null?'':r[c.k]);let w=0;for(const ch of s)w+=charW(ch,12);if(w>px)px=w});
  let hw=0;for(const ch of String(c.l))hw+=charW(ch,12);
  return Math.max(60,Math.round(hw+22),Math.min(360,Math.round(px+24)));
}
const colW=(t,c)=>{const k=t.id+'.'+c.k;const u=S.colw&&S.colw[k];if(u>0)return u;if(DEFW[k])return DEFW[k];
  if(c.t==='bool')return 60;if(c.t==='sel')return 84;if(c.t==='int'||c.t==='num')return 58;return autoColW(t,c)};
const trashOf=()=>D.trash||(D.trash=[]);
function tableHtml(t,pop){
  const ws=t.cols.map(c=>colW(t,c));
  const total=34+ws.reduce((a,b)=>a+b,0)+80;
  let h='';
  const gcount=trashOf().filter(g=>g.t===t.id).length;
  h+=`<div class="tools tbar" style="margin:0 0 6px">${pop?'':`<button id="tpop" title="この表だけを別のウィンドウに出します">${popViews.has(t.id)?'別窓を前面へ↗':'表を別窓で開く↗'}</button>`}<button id="tadd">行を追加</button>${t.special?'<button id="tclean">未使用の期間を削除</button>':'<button id="tsort" title="図の上から下・左から右の順に、表の行を並べ直します">並びを更新</button>'}<button id="tpaste">表計算から貼り付け</button>${gcount?`<button id="tpurge">削除済み(${gcount})を完全に消す</button>`:''}</div>`;
  h+=`<div class="tblwrap data"><table class="tbl data" style="table-layout:fixed;width:${total}px"><colgroup><col style="width:34px">${t.cols.map((c,j)=>`<col data-ck="${c.k}" style="width:${ws[j]}px">`).join('')}<col style="width:80px"></colgroup><thead><tr><th class="hd0" title="行の取っ手(クリックで行を選択)">#</th>`;
  t.cols.forEach(c=>h+=`<th>${esc(c.l)}<i class="rz" data-rz="${c.k}" title="ドラッグで幅を変更"></i></th>`);
  h+=`<th></th></tr></thead><tbody>`;
  const ghosts=trashOf().map((g,k)=>({g,k})).filter(x=>x.g.t===t.id);
  const ghostRow=({g,k})=>{
    const sum=t.cols.filter(c=>c.t!=='bool'&&c.t!=='int'&&c.t!=='num'&&c.t!=='sel').map(c=>g.row[c.k]).filter(Boolean).join(' / ')||'(空の行)';
    return `<tr class="ghost"><td>×</td><td colspan="${t.cols.length}" title="削除済みの行">削除済み: ${esc(sum)}</td><td><button class="sm" data-restore="${k}">復帰</button></td></tr>`;
  };
  const live=D[t.id];
  for(let i=0;i<=live.length;i++){
    ghosts.filter(x=>Math.min(x.g.at,live.length)===i).forEach(x=>{h+=ghostRow(x)});
    if(i===live.length)break;
    const row=live[i];
    h+=`<tr data-row="${i}" class="${S.__sel===t.id+':'+i?'rsel':''}"><td class="hd0">${i}</td>`;
    t.cols.forEach(c=>{
      const v=row[c.k];
      if(t.special&&c.k==='label'){
        const edge=(i===0||i===D.periods.length-1);
        h+=`<td>${edge?`<input data-r="${i}" data-c="${c.k}" value="${esc(v==null?(i===0?'過去':'現在'):v)}">`:''}</td>`;return;
      }
      if(c.t==='bool')h+=`<td><input type="checkbox" data-r="${i}" data-c="${c.k}" ${v?'checked':''}></td>`;
      else if(c.t==='sel')h+=`<td><select data-r="${i}" data-c="${c.k}">${c.opts.map(o=>`<option value="${o[0]}" ${o[0]===v?'selected':''}>${o[1]}</option>`).join('')}</select></td>`;
      else if(c.t==='num'||c.t==='int')h+=`<td class="n"><input type="number" step="${c.t==='int'?1:0.1}" data-r="${i}" data-c="${c.k}" value="${v==null?'':esc(v)}"></td>`;
      else h+=`<td><input data-r="${i}" data-c="${c.k}" value="${v==null?'':esc(v)}" title="${esc(v==null?'':v)}"></td>`;
    });
    h+=`<td style="white-space:nowrap">${t.special?`<button class="sm" data-ins="${i}" title="この前に挿入">＋</button> `:''}<button class="sm" data-del="${i}" title="削除">×</button></td></tr>`;
  }
  h+=`</tbody></table></div>`;
  return h;
}
function dataHtml(){
  const t=TABLES.find(x=>x.id===tblNow);
  const ws=t.cols.map(c=>colW(t,c));
  const total=34+ws.reduce((a,b)=>a+b,0)+80;
  let h=`<div class="tools" style="margin-top:0"><label style="flex:1;display:flex;align-items:center;gap:6px">タイトル <input type="text" id="ttl" value="${esc(D.title)}" style="flex:1;font:inherit;padding:3px 6px;border:1px solid var(--ui-line);border-radius:4px"></label></div>
    <div class="tbsw">${TABLES.map(x=>`<button data-tb="${x.id}" class="${x.id===tblNow?'on':''}">${esc(x.name)} <span>${D[x.id].length}</span></button>`).join('')}</div>
    <p class="note">${esc(t.help)}</p>`;
  h+=tableHtml(t,false);
  return h;
}
function remapPeriods(fn){
  // fn(p) -> 新しいp(期間の追加/削除に伴い、要素の所属期間を付け替える)
  const f=(e,pk,dk)=>{const np=fn(e[pk],e[dk]);e[pk]=np.p;e[dk]=np.dx};
  D.boxes.forEach(e=>f(e,'p','dx'));D.rels.forEach(e=>f(e,'p','dx'));D.owners.forEach(e=>f(e,'p','dx'));(D.texts||[]).forEach(e=>f(e,'p','dx'));
  D.lines.forEach(e=>{f(e,'p1','dx1');f(e,'p2','dx2')});D.arrows.forEach(e=>{f(e,'p1','dx1');f(e,'p2','dx2')});
}
function sortRows(id){
  const key=r=>num(r.y!=null?r.y:r.y1)*1000+3*num(r.p!=null?r.p:r.p1)+num(r.dx!=null?r.dx:r.dx1);
  D[id].sort((a,b)=>key(a)-key(b));
}
const sortAllRows=()=>TABLES.filter(x=>!x.special).forEach(x=>{if(D[x.id])sortRows(x.id)});
function bindData(t,root,isPop){
  t=t||TABLES.find(x=>x.id===tblNow);root=root||PDOC.getElementById('tabbody');
  const doc=root.ownerDocument,win=doc.defaultView;
  const pconfirm=m=>win.confirm(m),palert=m=>win.alert(m);
  const $=id=>root.querySelector('#'+id);
  const rf=()=>refresh(root);                       // 値の書き換え(この表は描き直さない)
  const rd=()=>{redrawTable(t,root);refresh(root)};  // 行の増減など(この表を描き直す)
  root.querySelectorAll('[data-tb]').forEach(b=>b.onclick=()=>{tblNow=b.dataset.tb;drawPanel()});
  root.querySelectorAll('[data-restore]').forEach(b=>b.onclick=()=>{
    const k=+b.dataset.restore,g=trashOf().splice(k,1)[0];if(!g)return;
    D[t.id].splice(Math.min(g.at,D[t.id].length),0,g.row);rd();
  });
  if($('tpurge'))$('tpurge').onclick=()=>{if(pconfirm('この表の削除済みの行を、完全に消します。元に戻せません。よろしいですか?')){D.trash=trashOf().filter(g=>g.t!==t.id);rd()}};
  root.querySelectorAll('.rz').forEach(h=>h.onmousedown=e=>{
    e.preventDefault();e.stopPropagation();
    const ck=h.dataset.rz,col=root.querySelector(`col[data-ck="${ck}"]`),tb=root.querySelector('table.data');
    const x0=e.clientX,w0=col.getBoundingClientRect().width;
    const mv=ev=>{const w=Math.max(36,Math.round(w0+ev.clientX-x0));col.style.width=w+'px';
      tb.style.width=(34+80+[...tb.querySelectorAll('col[data-ck]')].reduce((a,c)=>a+parseFloat(c.style.width),0))+'px';};
    const up=ev=>{doc.removeEventListener('mousemove',mv);doc.removeEventListener('mouseup',up);
      const w=Math.max(36,Math.round(w0+ev.clientX-x0));(S.colw||(S.colw={}))[t.id+'.'+ck]=w;persist()};
    doc.addEventListener('mousemove',mv);doc.addEventListener('mouseup',up);
  });
  if($('ttl'))$('ttl').onchange=e=>{D.title=e.target.value;rf()};
  root.querySelectorAll('[data-r]').forEach(el=>{
    el.onchange=()=>{
      const row=D[t.id][+el.dataset.r],c=t.cols.find(c=>c.k===el.dataset.c);
      let v=el.type==='checkbox'?el.checked:el.value;
      if(c.t==='num'||c.t==='int')v=el.value===''?0:num(el.value);
      if(t.id==='texts'&&c.k==='reserve'){if(v&&!row.reserve)reserveOn(row);else if(!v&&row.reserve)reserveOff(row)}
      else row[c.k]=v;
      rf();
    };
  });
  root.querySelectorAll('tr[data-row]').forEach(tr=>{
    const go=()=>{if(!t.special)selectFromRow(t.id,+tr.dataset.row)};
    tr.addEventListener('focusin',go);tr.addEventListener('click',go);
  });
  root.querySelectorAll('[data-del]').forEach(b=>b.onclick=()=>{
    const i=+b.dataset.del;
    if(!pconfirm(t.special?`${i}番目の期間を削除します。よろしいですか?`:`${i}番の行を削除します。削除後も一覧に残り、「復帰」で戻せます。よろしいですか?`))return;
    if(t.special){
      if(D.periods.length<=3){palert('期間は端の2列+1列以上必要です');return}
      if(i===0||i===D.periods.length-1){palert('「過去」「現在」の列は削除できません');return}
      D.periods.splice(i,1);
      remapPeriods((p,dx)=>p===i?{p:i-1,dx:num(dx)+3}:(p>i?{p:p-1,dx:num(dx)}:{p,dx:num(dx)}));
    }else{const row=D[t.id].splice(i,1)[0];if(t.id==='texts'&&row.reserve)reserveOff(row);trashOf().push({t:t.id,at:i,row})}
    rd();
  });
  root.querySelectorAll('[data-ins]').forEach(b=>b.onclick=()=>{
    const i=+b.dataset.ins;if(i===0){palert('「過去」の前には挿入できません');return}
    D.periods.splice(i,0,{era:'',year:'',month:'',kind:'mid'});
    remapPeriods((p,dx)=>p>=i?{p:p+1,dx:num(dx)}:{p,dx:num(dx)});
    rd();
  });
  $('tadd').onclick=()=>{
    if(t.special){const i=D.periods.length-1;D.periods.splice(i,0,newRow('periods'));remapPeriods((p,dx)=>p>=i?{p:p+1,dx:num(dx)}:{p,dx:num(dx)})}
    else D[t.id].push(newRow(t.id));
    rd();
  };
  if($('tclean'))$('tclean').onclick=()=>{
    const used=new Set();const add=(e,pk,dk)=>{used.add(Math.max(0,Math.min(D.periods.length-1,num(e[pk]))))};
    D.boxes.forEach(e=>add(e,'p'));D.rels.forEach(e=>add(e,'p'));D.owners.forEach(e=>add(e,'p'));(D.texts||[]).forEach(e=>add(e,'p'));
    D.lines.forEach(e=>{add(e,'p1');add(e,'p2')});D.arrows.forEach(e=>{add(e,'p1');add(e,'p2')});
    let removed=0;
    for(let i=D.periods.length-2;i>=1;i--){
      if(!used.has(i)){D.periods.splice(i,1);removed++;
        remapPeriods((p,dx)=>p===i?{p:i-1,dx:num(dx)+3}:(p>i?{p:p-1,dx:num(dx)}:{p,dx:num(dx)}));}
    }
    palert(removed+' 列を削除しました');rd();
  };
  if($('tsort'))$('tsort').onclick=()=>{sortRows(t.id);rd()};
  $('tpaste').onclick=()=>openPaste(t);
  if($('tpop'))$('tpop').onclick=()=>openPop(t.id);
  root.querySelectorAll('tr[data-row]>td:first-child').forEach(td=>td.title='クリックで行を選択(図に反映)');
}

