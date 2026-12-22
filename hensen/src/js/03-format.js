/* ===================== 日付・所有者の表記 ===================== */
const ERAS={M:{n:'明治',off:1867},T:{n:'大正',off:1911},S:{n:'昭和',off:1925},H:{n:'平成',off:1988},R:{n:'令和',off:2018}};
function eraOfYMD(y,m,d){
  // 西暦→元号(境界日を考慮。月日が無い年は、その年の大半を占める元号)
  const key=y*10000+(m||0)*100+(d||0);
  const B=[['R',20190501],['H',19890108],['S',19261225],['T',19120730],['M',18680125]];
  for(const [e,k] of B){
    if(m){ if(key>=k)return e }
    else { const ky=Math.floor(k/10000); if(y>ky||(y===ky&&(e==='H'||e==='R'||e==='M'||e==='T')&&true&&(k%10000)<=700)){ if(y>=ky)return e } }
  }
  return 'M';
}
function fmtDate(dt){
  if(!dt||!dt.y)return '';
  const prec=S['date.prec']||'ym',era=S['date.era']||'seireki',style=S['date.style']||'kanji';
  const hasQ=!!(dt.qy||dt.qm||dt.qd);
  const wa=era==='wareki'||!!dt.qy;           // 年が「?」を含むときは元の和暦のまま
  const mtxt=dt.qm||(dt.m?String(dt.m):'');
  const dtxt=dt.qd||(dt.d?String(dt.d):'');
  const m=(prec==='ym'||prec==='ymd')?mtxt:'';
  const d=(prec==='ymd'&&m)?dtxt:'';
  let ys;
  if(wa){
    let e=dt.e,n=dt.qy||dt.n;
    if(!e||dt.n==null){e=eraOfYMD(dt.y,dt.m,dt.d);n=dt.y-ERAS[e].off}
    ys=style==='dot'?`${e}${n}`:`${ERAS[e].n}${n}年`;
  }else ys=style==='dot'?`${dt.y}`:`${dt.y}年`;
  if(style==='dot')return ys+(m?`.${m}`:'')+(d?`.${d}`:'');
  return ys+(m?`${m}月`:'')+(d?`${d}日`:'');
}
function eraLabel(y){const e=eraOfYMD(y,null,null);return `${ERAS[e].n}${y-ERAS[e].off}年`}

