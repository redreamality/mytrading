function spark(e,sym,m){
  const path=paths[sym][e.i].slice(0,days()+1), dates=sessions[m][e.i].slice(0,path.length);
  return sparkLine(path,days(),dates.indexOf(windows[m][e.i][period]?.[1]));
}

function sparkLine(path,scale,end){
  if (!path.length) return '<span class="gap"></span>';
  const lo=Math.min(...path), span=Math.max(...path)-lo;
  const y=v=>span ? +(26-22*(v-lo)/span).toFixed(1) : 15;
  const pts=path.map((v,i)=>[5+i*70/scale,y(v)]);
  const dot=end<0 ? "" : `<circle cx="${pts[end][0]}" cy="${pts[end][1]}" r="2.6" fill="currentColor"/>`;
  return `<svg viewBox="0 0 80 30" aria-hidden="true" fill="none" stroke="currentColor">
    <path d="M3 ${pts[0][1]}H77" stroke-dasharray="2 2" opacity=".48"/>
    <polyline points="${pts.join(" ")}" stroke-linejoin="round" stroke-width="1.8"/>${dot}</svg>`;
}

function stockPath(i,sym,m){
  const p=paths[sym][i].slice(0,days()+1), dates=sessions[m][i];
  if (!p.length) return "";
  return '<h3>后 '+days()+' 日收盘价 · 已覆盖 '+(p.length-1)+' 日</h3><div class="closes">'+p.map((v,j)=>
    `<span>${dates[j].slice(5)}<br><strong>${v}</strong><br>${j?pct((v/p[0]-1)*100):"基准"}</span>`).join("")+"</div>";
}

function partner(row, day){
  const [code,name,,date,note,url]=row;
  const p=parts[code];
  const role=p ? [p.stage,p.product,p.tier].join(" · ") : "昇腾整机生态";
  const timing=day && day<date ? "（晚于本事件）" : "";
  return `<p>${sourceLink(url,name+" "+code)} · ${esc(role)}<br>
    ${esc(date+timing)}　${esc(note)}</p>`;
}

$("thead").addEventListener("click",ev=>{
  const code=ev.target.closest("button")?.dataset.code;
  if (code) showPanel("产品与供货证据",partner(stocks.find(s=>s[0]===code)));
});

$("#hardware").onclick=()=>{
  const tabs=hardware.map((h,i)=>`<button data-unit="${i}">${esc(h.name)}</button>`);
  tabs.push(`<button data-unit="-1">上游企业</button>`);
  showPanel("昇腾服务器与成本结构",`<nav>${tabs.join("")}</nav><section></section>`);
  const select=i=>{
    for (const b of document.querySelectorAll("nav button"))
      b.setAttribute("aria-pressed",String(+b.dataset.unit===i));
    const h=hardware[i];
    $("section").innerHTML=h?`<h3>${esc(h.unit)}</h3><p>${esc(h.note)}</p>
      ${h.rows.map(([item,spec,cost,url])=>
        `<div class="component"><strong>${sourceLink(url,item)}</strong>
        <span>${esc(spec)}</span><span>${esc(cost)}</span></div>`).join("")}`:
      `<p>华为客户、产品认证及上游材料关系，均不单独证明某台昇腾服务器采购了该产品。</p>
        ${stocks.filter(s=>s[2]==="CN").map(row=>partner(row)).join("")}`;
  };
  $("nav").onclick=ev=>{ if(ev.target.matches("button")) select(+ev.target.dataset.unit); };
  select(0);
};
