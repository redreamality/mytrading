const expanded = new Set();
const monthId = e => e.date.slice(0,7);
const months = [];
const firstMonth = new Date(monthId(events.at(-1))+"-01T00:00:00Z");
while (firstMonth.toISOString().slice(0,7)<=monthId(events[0])) {
  months.push(firstMonth.toISOString().slice(0,7));
  firstMonth.setUTCMonth(firstMonth.getUTCMonth()+1);
}
let monthGroups;
for(const b of document.querySelectorAll("[data-view]")) b.onclick=()=>{
  monthly=b.dataset.view==="month";
  draw();
};

function cumulative(e,sym,m) {
  const end=prices[sym][e.i][period];
  const size=[1,1,3,5,5,10,20][period];
  if(size===1) return [0,end];
  const p=paths[sym][e.i];
  // 盘中发布时，首日起算的第一个价格是公告前收盘，晚于收盘则与次日起算相同。
  if(period===4 && windows[m][e.i][4][0]!==sessions[m][e.i][0]){
    const first=prices[sym][e.i][0]/100+1;
    return [0,...p.slice(0,4).map(x=>(first*x/p[0]-1)*100),end];
  }
  return [0,...p.slice(1,size).map(x=>(x/p[0]-1)*100),end];
}

function monthlyCell(key,rows,[sym,name,m]) {
  const included = $("#only").checked ? rows.filter(e=>mark(e,sym)) : rows;
  if (!included.length) return '<td class="masked"></td>';
  const curves=included.filter(e=>prices[sym][e.i][period]!=null).map(e=>cumulative(e,sym,m));
  const path=curves.length ? curves[0].map((_,i)=>median(curves.map(c=>c[i]))) : [];
  const v=path.at(-1);
  const tip=key+" · "+name+" · "+curves.length+"/"+included.length+" 条有效 · "+pct(v);
  return `<td><button data-month="${key}" data-s="${sym}" style="${heat(v)}" title="${esc(tip)}">
    ${sparkLine(path,path.length-1,path.length-1)}<span>${pct(v)}</span><small>n=${curves.length}</small></button></td>`;
}

function monthTitle(key,rows,peak) {
  if (!rows.length) return `<div class="emptyMonth">${key} <small>无匹配事件</small></div>`;
  const open = expanded.has(key);
  const makers=[...new Set(rows.map(e=>e.maker))];
  const label=rows.length===1 ? rows[0].title : makers.slice(0,3).join(" · ")+(makers.length>3?" 等":"");
  return `<button data-month="${key}" aria-expanded="${open}" title="${esc(rows.map(e=>e.title).join("、"))}">
    <span>${open?"▾":"▸"} ${key}</span><strong>${rows.length} 条</strong>
    <i style="width:${100*rows.length/peak}%"></i><small>${esc(label)}</small></button>`;
}

function renderMonths(rows,cols){
  monthGroups = new Map(months.map(k=>[k,[]]));
  for(const e of rows) monthGroups.get(monthId(e)).push(e);
  const peak = Math.max(1,...Array.from(monthGroups.values(),r=>r.length));
  return (desc?[...months].reverse():months).map(key=>{
    const group = monthGroups.get(key);
    const cells = group.length ? cols.map(s=>monthlyCell(key,group,s)).join("") :
      `<td class="blank" colspan="${cols.length}"></td>`;
    return `<tr class="month" data-key="${key}"><th class="pin" scope="row">${monthTitle(key,group,peak)}</th>${pulseCells(group,key)}${cells}</tr>`+
      (expanded.has(key)?group.map(e=>renderRow(e,cols)).join(""):"");
  }).join("");
}

function monthClick(button) {
  const {month:key,s:sym}=button.dataset;
  if(!sym){
    if(expanded.has(key)) expanded.delete(key); else expanded.add(key);
    draw(true);
    document.querySelector(`th button[data-month="${key}"]`).focus({preventScroll:true});
    return;
  }
  monthDetail(key,sym);
}

function monthDetail(key,sym) {
  const rows=monthGroups.get(key).filter(e=>!$("#only").checked||mark(e,sym));
  const values=rows.map(e=>value(e,sym)).filter(v=>v!=null);
  const name=stocks.find(s=>s[0]===sym)[1];
  const interval=document.querySelector('[data-p][aria-pressed=true]').textContent;
  showPanel(key+" · "+name,
    `<p>${interval} · 中位数 <strong>${pct(median(values))}</strong> · 有效 ${values.length} / ${rows.length} 条</p>`+
    rows.map(e=>`<button class="observation" data-event="${e.i}">
      <span>${e.date.slice(5)} ${esc(e.title)}<small>${esc(e.maker)} · ${e.modality} · ${e.kind}</small></span>
      <strong style="${heat(value(e,sym))}">${pct(value(e,sym))}</strong></button>`).join("")+
    (rows.length>values.length?"<p>空值：未上市、窗口未满、行情中断或跨拆股日，未计入中位数。</p>":""));
  for(const b of document.querySelectorAll(".observation")) b.onclick=()=>{
    showDetail(+b.dataset.event,sym);
    $("article").insertAdjacentHTML("afterbegin",'<button id="backMonth">← 月度明细</button>');
    $("#backMonth").onclick=()=>monthDetail(key,sym);
  };
}
