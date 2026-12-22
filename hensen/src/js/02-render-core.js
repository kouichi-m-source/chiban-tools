/* ===================== 描画コア(DOMに触れない) ===================== */
const CW=33, RH=80/3, HDR=9, PAD=3, MINW=22, PT=96/72, MMPX=25.4/96;
const PAPERS={a4p:{w:210,h:297},a4l:{w:297,h:210},a3l:{w:420,h:297},a3p:{w:297,h:420}};
const esc=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const num=(v,d=0)=>{const n=parseFloat(v);return isFinite(n)?n:d};
const f2=v=>Math.round(v*100)/100;

function xOf(e,pk,dk){
  const np=D.periods.length;
  const p=Math.max(0,Math.min(num(e[pk]),np-1));
  return 3*p+num(e[dk]);
}
function charW(ch,fs){
  const c=ch.charCodeAt(0);
  if(c>=0x20&&c<=0x7e) return fs*(/[0-9A-Za-z]/.test(ch)?0.56:0.36);
  return fs;
}
function wrapText(str,wpx,fs){
  const out=[];let cur='',w=0;
  for(const ch of String(str)){
    const cw=charW(ch,fs);
    if(cur&&w+cw>wpx){out.push(cur);cur='';w=0}
    cur+=ch;w+=cw;
  }
  if(cur)out.push(cur);
  return out;
}
function ownerLines(o){
  const fs=S['own.fs']*PT, wpx=Math.max(10,num(o.w,3)*CW-5);
  const t=String(o.text||'');
  const i=t.indexOf('.');
  let lines=[];
  if(o.dt&&o.dt.y){
    const ds=fmtDate(o.dt);
    lines=(ds?wrapText(ds,wpx,fs):[]).concat(wrapText(t,wpx,fs));
  }else if(o.plain){lines=wrapText(t,wpx,fs)
  }else if(i>=0){
    lines=lines.concat(wrapText(t.slice(0,i),wpx,fs),wrapText(t.slice(i+1),wpx,fs));
  }else lines=wrapText(t,wpx,fs);
  return lines;
}

