/* K뷰티 CRM — shared chrome components */
const { useState: __useState } = React;

const I = {
  grid: <svg viewBox="0 0 20 20" className="ico"><rect x="3" y="3" width="6" height="6" rx="1"/><rect x="11" y="3" width="6" height="6" rx="1"/><rect x="3" y="11" width="6" height="6" rx="1"/><rect x="11" y="11" width="6" height="6" rx="1"/></svg>,
  donut: <svg viewBox="0 0 20 20" className="ico"><circle cx="10" cy="10" r="6"/><circle cx="10" cy="10" r="2"/></svg>,
  spark: <svg viewBox="0 0 20 20" className="ico"><path d="M3 13l4-5 3 3 4-6 3 4"/></svg>,
  plus: <svg viewBox="0 0 20 20" className="ico"><path d="M10 4v12M4 10h12"/></svg>,
  gear: <svg viewBox="0 0 20 20" className="ico"><circle cx="10" cy="10" r="2.5"/><path d="M10 2v2M10 16v2M2 10h2M16 10h2M4.2 4.2l1.4 1.4M14.4 14.4l1.4 1.4M4.2 15.8l1.4-1.4M14.4 5.6l1.4-1.4"/></svg>,
  back: <svg viewBox="0 0 20 20" className="ico"><path d="M12 4l-6 6 6 6"/></svg>,
  warn: <svg viewBox="0 0 20 20" className="ico"><path d="M10 3l8 14H2L10 3zM10 8v4M10 14.5v.5"/></svg>,
  bolt: <svg viewBox="0 0 20 20" className="ico"><path d="M11 2L4 12h5l-1 6 7-10h-5l1-6z"/></svg>,
  down: <svg viewBox="0 0 20 20" className="ico"><path d="M5 8l5 5 5-5"/></svg>,
  upRight: <svg viewBox="0 0 20 20" className="ico"><path d="M6 14L14 6M7 6h7v7"/></svg>,
  export_: <svg viewBox="0 0 20 20" className="ico"><path d="M10 3v10M5 8l5-5 5 5M3 15v2h14v-2"/></svg>,
  pin: <svg viewBox="0 0 20 20" className="ico"><path d="M10 11v6M6 4h8l-1 6H7L6 4z"/></svg>,
  msg: <svg viewBox="0 0 20 20" className="ico"><path d="M3 4h14v10H8l-4 3v-3H3V4z"/></svg>,
  search: <svg viewBox="0 0 20 20" className="ico"><circle cx="9" cy="9" r="5"/><path d="M13 13l4 4"/></svg>,
  filter: <svg viewBox="0 0 20 20" className="ico"><path d="M3 5h14M5 10h10M8 15h4"/></svg>,
  flow: <svg viewBox="0 0 20 20" className="ico"><circle cx="4" cy="6" r="2"/><circle cx="4" cy="14" r="2"/><circle cx="16" cy="10" r="2"/><path d="M6 6l8 4M6 14l8-4"/></svg>,
  chat: <svg viewBox="0 0 20 20" className="ico"><path d="M3 4h14v10H8l-4 3v-3H3V4z"/></svg>,
  user: <svg viewBox="0 0 20 20" className="ico"><circle cx="10" cy="7" r="3"/><path d="M3 17c1-3 4-5 7-5s6 2 7 5"/></svg>,
};

const fmtW = n => "₩"+Math.round(n).toLocaleString("ko-KR");
const fmtN = n => n.toLocaleString("ko-KR");

/* Sidebar: nav items linkable, `active` matches by key */
function Sidebar({active="customer"}){
  const items = [
  {k:"dashboard", ic:I.grid,  href:"/customers/dashboard/"},
  {k:"customer",  ic:I.donut, href:"/customers/single-customer/"},
  {k:"voice",     ic:I.chat,  href:"/customers/opinion/"},
  {k:"ai",        ic:I.bolt,  href:"/customers/ai-recommend/"},
];
  return (
    <div className="side">
      <div className="logo">KB</div>
      {items.map(it=>(
        <a key={it.k} className={"nav-btn"+(it.k===active?" active":"")} href={it.href}>{it.ic}</a>
      ))}
      <div className="spacer" />
      <button className="nav-btn">{I.gear}</button>
    </div>
  );
}

function TopBar({brand="롬앤", risk="⚠ 이탈위험 +12명"}){
  const brands = ["롬앤","아누아","조선미녀"];
  return (
    <div className="topbar">
      <div className="brand">K뷰티 CRM<span className="sep">|</span></div>
      <div className="brand-chips">
        {brands.map(b=>(
          <button key={b} className={"chip"+(b===brand?" active":"")}>{b}</button>
        ))}
      </div>
      <div className="grow" />
      {risk && <div className="risk-pill">{risk}</div>}
      <div className="time tnum">2026.04.19 03:00 배치완료</div>
    </div>
  );
}

function Tabs({active}){
  const tabs = [
  {k:"대시보드",   href:"/customers/dashboard/"},
  {k:"고객 분석",  href:"/customers/single-customer/"},
  {k:"여론 분석",  href:"/customers/opinion/"},
  {k:"AI 추천",    href:"/customers/ai-recommend/"},
];
  return (
    <div className="tabs">
      {tabs.map(t=>(
        <a key={t.k} className={"tab"+(t.k===active?" active":"")} href={t.href}>{t.k}</a>
      ))}
    </div>
  );
}

/* tiny sparkline */
function Spark({data, color="#FF4D7A", height=48}){
  const w = 240, h = height, pad = 4;
  const max = Math.max(...data), min = Math.min(...data);
  const stepX = (w-pad*2)/(data.length-1);
  const pts = data.map((v,i)=>{
    const x = pad + i*stepX;
    const y = pad + (h-pad*2) * (1 - (v-min)/(max-min||1));
    return [x,y];
  });
  const d = pts.map((p,i)=> (i?"L":"M")+p[0].toFixed(1)+","+p[1].toFixed(1)).join(" ");
  const dArea = d + ` L${pts[pts.length-1][0]},${h} L${pts[0][0]},${h} Z`;
  const gid = "sg_"+Math.random().toString(36).slice(2,7);
  return (
    <svg viewBox={`0 0 ${w} ${h}`} width="100%" height={h} preserveAspectRatio="none">
      <defs>
        <linearGradient id={gid} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity=".35"/>
          <stop offset="100%" stopColor={color} stopOpacity="0"/>
        </linearGradient>
      </defs>
      <path d={dArea} fill={"url(#"+gid+")"}/>
      <path d={d} fill="none" stroke={color} strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round"/>
      {pts.map((p,i)=> <circle key={i} cx={p[0]} cy={p[1]} r={i===pts.length-1?2.6:0} fill={color}/>)}
    </svg>
  );
}

/* export to global */
Object.assign(window, { I, fmtW, fmtN, Sidebar, TopBar, Tabs, Spark });
