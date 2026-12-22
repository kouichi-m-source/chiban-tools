/* ---- 設定タブ ---- */
/* 色・文字サイズ・線の太さの一覧表(行=部品 / 列=文字色・文字サイズ・線色・線太さ・塗り) */
const LOOK=[
  ['タイトル','title.color','title.fs','ttl.stroke','ttl.sw',null,'title.font'],
  ['凡例の枠',null,null,'leg.stroke','leg.sw',null],
  ['年表の見出し','hdr.text','hdr.fs','hdr.stroke','hdr.sw','hdr.fill','hdr.font'],
  ['地番ボックス','box.text','box.fs','box.stroke','box.sw','box.fill','box.font'],
  ['現存地番ボックス(灰色)','tgt.text','tgt.fs','tgt.stroke','tgt.sw','tgt.fill','tgt.font'],
  ['地目(宅地・畑など)','use.color','use.fs',null,null,null,'use.font'],
  ['自由文字(枠・線を含む)','txt.color','txt.fs','txt.stroke','txt.sw',null,'txt.font'],
  ['合筆・分筆のラベル','rel.color','rel.fs',null,null,null,'rel.font'],
  ['所有者(時期・名称)','own.color','own.fs',null,null,null,'own.font'],
  ['系統線(横線)',null,null,'lane.color','lane.sw',null],
  ['合筆の矢印',null,null,'merge.color','merge.sw',null],
  ['分筆の矢印',null,null,'split.color','split.sw',null],
  ['期間の中央線(点線)',null,null,'grid.color','grid.sw',null],
  ['行き先タグ',null,'cont.fs',null,null,null,'cont.font'],
];
LOOK.forEach(r=>{if(r[6]&&DEFAULT_S[r[6]]==null)DEFAULT_S[r[6]]=''});
const firstFont=f=>((String(f).match(/^\s*"?([^",]+)/)||[])[1]||'').trim();
const FONTS=[['','全体の設定'],['"Yu Gothic","Meiryo",sans-serif','游ゴシック'],['"Meiryo","Yu Gothic",sans-serif','メイリオ'],['"Noto Sans JP","Hiragino Sans",sans-serif','ゴシック(Noto)'],['"BIZ UDPGothic","Yu Gothic",sans-serif','BIZ UDPゴシック'],['"MS PGothic","MS Gothic",sans-serif','MS Pゴシック'],['"Yu Mincho","Hiragino Mincho ProN","Noto Serif JP",serif','游明朝'],['"BIZ UDPMincho","Yu Mincho",serif','BIZ UDP明朝'],['"MS PMincho","MS Mincho",serif','MS P明朝']];
const LOOK_KEYS=new Set(LOOK.flatMap(r=>r.slice(1).filter(Boolean)));
SCHEMA.forEach(g=>{g.items=g.items.filter(it=>!LOOK_KEYS.has(it.k))});
for(let i=SCHEMA.length-1;i>=0;i--)if(!SCHEMA[i].items.length)SCHEMA.splice(i,1);
function lookHtml(){
  const cell=(k,kind)=>{
    if(!k)return '<td class="na"></td>';
    const v=S[k];
    if(kind==='c')return `<td><input type="color" data-k="${k}" value="${esc(v)}"></td>`;
    if(kind==='t')return `<td><select data-k="${k}" class="fsel">${FONTS.map(o=>`<option value="${esc(o[0])}" ${o[0]===(v||'')?'selected':''}>${o[0]===''?firstFont(S.font)+'(既定)':o[1]}</option>`).join('')}</select></td>`;
    return `<td class="n"><input type="number" data-k="${k}" value="${esc(v)}" step="${kind==='f'?1:0.25}" min="0"></td>`;
  };
  let h=`<div class="grp"><h3>色・文字サイズ・線の太さ(一覧)</h3><div style="padding:6px 8px"><div class="tblwrap" style="max-height:none"><table class="tbl look"><thead><tr><th>部品</th><th>文字色</th><th>文字<br>(pt)</th><th>フォント</th><th>線・枠<br>の色</th><th>線<br>(pt)</th><th>塗り</th><th></th></tr></thead><tbody>`;
  LOOK.forEach((r,i)=>{
    h+=`<tr><th style="font-weight:500">${esc(r[0])}</th>${cell(r[1],'c')}${cell(r[2],'f')}${cell(r[6]&&(r[1]||r[2])?r[6]:null,'t')}${cell(r[3],'c')}${cell(r[4],'w')}${cell(r[5],'c')}<td><button class="sm" data-lookrst="${i}" title="この行を初期値に戻す">↺</button></td></tr>`;
  });
  h+=`</tbody></table></div><div class="tools"><button id="rstLook">一覧をすべて初期値に戻す</button></div><p class="note">線・枠の色は、ボックスの枠・矢印・系統線などの線の色です。空欄の部分は、その部品に当てはまりません。</p></div></div>`;
  return h;
}
function settingsHtml(){
  let h=`<p class="note">色・線の太さ・文字サイズの初期値は元のExcel版の書式です。太さと文字サイズは拡大率を掛ける前の値(pt)です。<br><span id="pinfo"></span></p>`;
  h+=lookHtml();
  SCHEMA.forEach((g,gi)=>{
    h+=`<div class="grp"><h3>${esc(g.g)}</h3><div class="rows">`;
    g.items.forEach(it=>{
      const v=S[it.k];let inp='';
      if(it.t==='color')inp=`<input type="color" data-k="${it.k}" value="${esc(v)}">`;
      else if(it.t==='bool')inp=`<input type="checkbox" data-k="${it.k}" ${v?'checked':''}>`;
      else if(it.t==='sel')inp=`<select data-k="${it.k}">${it.opts.map(o=>`<option value="${o[0]}" ${o[0]===v?'selected':''}>${o[1]}</option>`).join('')}</select>`;
      else if(it.t==='num')inp=`<input type="number" data-k="${it.k}" value="${esc(v)}" step="${it.step||1}">`;
      else inp=`<input type="text" data-k="${it.k}" value="${esc(v)}" placeholder="${esc(it.ph||'')}">`;
      h+=`<label>${esc(it.l)}</label><div>${inp}</div>`;
    });
    h+=`</div></div>`;
  });
  h+=`<div class="tools"><button id="rstS">書式をExcel版の初期値に戻す</button><button id="rstD">サンプルデータに戻す</button></div>`;
  return h;
}
function bindSettings(){
  PDOC.querySelectorAll('#tabbody [data-k]').forEach(el=>{
    el.onchange=el.oninput=()=>{
      const k=el.dataset.k;
      S[k]=el.type==='checkbox'?el.checked:(el.type==='number'?num(el.value):el.value);
      refresh();
    };
  });
  PDOC.querySelectorAll('#tabbody [data-lookrst]').forEach(b=>b.onclick=()=>{
    LOOK[+b.dataset.lookrst].slice(1).filter(Boolean).forEach(k=>{S[k]=DEFAULT_S[k]});drawPanel();refresh();
  });
  const rl=document.getElementById('rstLook');
  if(rl)rl.onclick=()=>{if(pconfirm('一覧の色・文字サイズ・線の太さを、すべて初期値に戻します。')){LOOK_KEYS.forEach(k=>{S[k]=DEFAULT_S[k]});drawPanel();refresh()}};
  const rs=document.getElementById('rstS');
  if(rs)rs.onclick=()=>{if(pconfirm('書式を初期値に戻します。')){const keep={paper:S.paper,scaleMode:S.scaleMode,pct:S.pct,margin:S.margin};S=Object.assign({},DEFAULT_S,keep);drawPanel();refresh()}};
  const rd=document.getElementById('rstD');
  if(rd)rd.onclick=()=>{if(pconfirm('入力したデータを破棄して、サンプルデータに戻します。')){D=structuredClone(DEFAULT_DATA);drawPanel();refresh()}};
}

