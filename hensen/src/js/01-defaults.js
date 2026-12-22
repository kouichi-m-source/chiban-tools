/* ===================== 既定データ(Excel版の書式) ===================== */
const DATA_VER = 4;
const DEFAULT_DATA = {"title":"地番変遷図","periods":[{"label":"過去","era":"","year":"","month":"","kind":"past"},{"label":"現在","era":"","year":"","month":"","kind":"now"}],"boxes":[],"rels":[],"owners":[],"lines":[],"arrows":[],"texts":[],"groups":null};

/* ===================== 既定設定(Excel版の書式) ===================== */
const DEFAULT_S = {
  paper:'a4p', scaleMode:'fit', pct:100, maxPct:200, margin:10, breaks:'',
  font:'"Noto Sans JP","Yu Gothic","Meiryo","Hiragino Sans",sans-serif',
  'title.fs':28,'title.color':'#000000',
  'leg.show':true,
  'hdr.fill':'#D2DBE5','hdr.stroke':'#000000','hdr.sw':0.75,'hdr.fs':11,'hdr.text':'#000000',
  'box.stroke':'#000000','box.sw':0.75,'box.fill':'#FFFFFF','box.text':'#000000','box.fs':11,
  'tgt.stroke':'#000000','tgt.sw':0.75,'tgt.fill':'#D2DBE5','tgt.text':'#000000','tgt.fs':11,
  'use.color':'#000000','use.fs':11,
  'txt.color':'#000000','txt.fs':11,'txt.stroke':'#000000','txt.sw':0.75,
  'rel.color':'#000000','rel.fs':8,
  'own.color':'#000000','own.fs':8,
  'lane.color':'#000000','lane.sw':0.75,
  'merge.color':'#FF0000','merge.sw':3,
  'split.color':'#00B0F0','split.sw':3,
  'grid.show':true,'grid.color':'#D9D9D9','grid.sw':1.5,'grid.dash':'6 4',
  'cont.show':true,'cont.fs':7,'cont.len':2.5,
  'ttl.frame':false,'ttl.w':0,'ttl.h':2.6,'ttl.stroke':'#000000','ttl.sw':0.75,
  'design.style':'round','date.era':'seireki','date.prec':'ym','date.style':'kanji','flag.show':true,'leg.frame':true,'leg.w':15,'leg.h':2.6,'leg.stroke':'#000000','leg.sw':0.75,
  nearRows:8
};

const SCHEMA = [
  {g:'用紙・出力', items:[
    {k:'maxPct',l:'自動倍率の上限(%)',t:'num',step:10},
    {k:'breaks',l:'ページ区切りの行(手動)',t:'text',ph:'例: 60,120  空欄=自動'},
  ]},
  {g:'タイトル(枠)', items:[
    {k:'title.fs',l:'文字サイズ(pt)',t:'num',step:1},
    {k:'title.color',l:'文字の色',t:'color'},
    {k:'ttl.frame',l:'枠で囲む',t:'bool'},
    {k:'ttl.w',l:'枠の幅(セル数、0=凡例の手前まで自動)',t:'num',step:1},
    {k:'ttl.h',l:'枠の高さ(行数、最大2.9)',t:'num',step:0.1},
    {k:'ttl.stroke',l:'枠線の色',t:'color'},
    {k:'ttl.sw',l:'枠線の太さ(pt)',t:'num',step:0.25},
  ]},
  {g:'デザイン', items:[
    {k:'design.style',l:'図の形',t:'sel',opts:[['round','丸いボックス・矢印をボックスの縁につなぐ'],['excel','Excel風(従来)']]},
  ]},
  {g:'所有者の日付表記', items:[
    {k:'date.era',l:'年の表記',t:'sel',opts:[['seireki','西暦'],['wareki','和暦']]},
    {k:'date.prec',l:'どこまで表示',t:'sel',opts:[['y','年のみ'],['ym','年月まで'],['ymd','年月日まで']]},
    {k:'date.style',l:'書き方',t:'sel',opts:[['kanji','1982年7月'],['dot','1982.7']]},
    {k:'flag.show',l:'注意(除外・シートなし等)の目印を表示(全体)',t:'bool'},
  ]},
  {g:'凡例(枠)', items:[
    {k:'leg.show',l:'凡例を表示',t:'bool'},
    {k:'leg.frame',l:'枠で囲む',t:'bool'},
    {k:'leg.w',l:'枠の幅(セル数)',t:'num',step:1},
    {k:'leg.h',l:'枠の高さ(行数、最大2.9)',t:'num',step:0.1},
    {k:'leg.stroke',l:'枠線の色',t:'color'},
    {k:'leg.sw',l:'枠線の太さ(pt)',t:'num',step:0.25},
  ]},
  {g:'年表の見出し(期間)', items:[
    {k:'hdr.fill',l:'塗り',t:'color'},
    {k:'hdr.stroke',l:'線の色',t:'color'},
    {k:'hdr.sw',l:'線の太さ(pt)',t:'num',step:0.25},
    {k:'hdr.text',l:'文字の色',t:'color'},
    {k:'hdr.fs',l:'文字サイズ(pt)',t:'num',step:0.5},
  ]},
  {g:'地番ボックス', items:[
    {k:'box.stroke',l:'枠線の色',t:'color'},
    {k:'box.sw',l:'枠線の太さ(pt)',t:'num',step:0.25},
    {k:'box.fill',l:'塗り',t:'color'},
    {k:'box.text',l:'文字の色',t:'color'},
    {k:'box.fs',l:'文字サイズ(pt)',t:'num',step:0.5},
  ]},
  {g:'現存地番ボックス', items:[
    {k:'tgt.stroke',l:'枠線の色',t:'color'},
    {k:'tgt.sw',l:'枠線の太さ(pt)',t:'num',step:0.25},
    {k:'tgt.fill',l:'塗り',t:'color'},
    {k:'tgt.text',l:'文字の色',t:'color'},
    {k:'tgt.fs',l:'文字サイズ(pt)',t:'num',step:0.5},
  ]},
  {g:'地目ラベル(宅地・畑など)', items:[
    {k:'use.color',l:'文字の色',t:'color'},
    {k:'use.fs',l:'文字サイズ(pt)',t:'num',step:0.5},
  ]},
  {g:'合筆・分筆ラベル', items:[
    {k:'rel.color',l:'文字の色',t:'color'},
    {k:'rel.fs',l:'文字サイズ(pt)',t:'num',step:0.5},
  ]},
  {g:'所有権者(時期・名称)', items:[
    {k:'own.color',l:'文字の色',t:'color'},
    {k:'own.fs',l:'文字サイズ(pt)',t:'num',step:0.5},
  ]},
  {g:'系統線(地番の存続を示す横線)', items:[
    {k:'lane.color',l:'線の色',t:'color'},
    {k:'lane.sw',l:'線の太さ(pt)',t:'num',step:0.25},
  ]},
  {g:'合筆の矢印', items:[
    {k:'merge.color',l:'線の色',t:'color'},
    {k:'merge.sw',l:'線の太さ(pt)',t:'num',step:0.5},
  ]},
  {g:'分筆の矢印', items:[
    {k:'split.color',l:'線の色',t:'color'},
    {k:'split.sw',l:'線の太さ(pt)',t:'num',step:0.5},
  ]},
  {g:'期間の中央線(点線)', items:[
    {k:'grid.show',l:'表示する',t:'bool'},
    {k:'grid.color',l:'線の色',t:'color'},
    {k:'grid.sw',l:'線の太さ(pt)',t:'num',step:0.25},
  ]},
  {g:'行き先タグ(ページをまたぐ矢印)', items:[
    {k:'cont.show',l:'表示する',t:'bool'},
    {k:'cont.fs',l:'文字サイズ(pt)',t:'num',step:0.5},
    {k:'cont.len',l:'矢印の長さ(行数)',t:'num',step:0.5},
  ]},
];

