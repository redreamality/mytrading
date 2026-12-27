"use strict";
const $ = s => document.querySelector(s);
const {events, stocks, prices, windows, paths, sessions, parts, hardware, community} = JSON.parse($("#dataset").textContent);
const esc = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;")
  .replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;");
const pct = v => v == null ? "—" : (v>0 ? "+" : "") + v.toFixed(2) + "%";
const captions = ["首个可反应交易日", "公告日后第 1 个交易日", "公告日后 3 个交易日累计",
                  "公告日后 5 个交易日累计", "含首个可反应交易日的 5 日累计",
                  "公告日后 10 个交易日累计","公告日后 20 个交易日累计"];
const days=()=>period===6?20:period===5?10:5;
let period = 3, desc = true, monthly = true;
const brands={"阿里巴巴":"Qwen","小米":"MiMo","美团":"LongCat","百度":"文心","腾讯":"混元","商汤":"日日新",
  "字节跳动":"豆包","月之暗面":"Kimi","Google":"Gemini · Gemma 等","快手":"可灵","亚马逊":"Nova","Meta":"Llama","xAI":"Grok","Anthropic":"Claude"};
const normalize = s => s.toLowerCase().replaceAll(/\s+/g,"");

function matches(e) {
  if (signalStage !== null && (!e.signal || stageOf(e.signal)<signalStage)) return false;
  if ($("#rated").checked && e.pulse.score==null) return false;
  const q = normalize($("#query").value);
  if (!active("maker",e.maker) || !active("openness",e.openness.status) || !active("modality",e.modality)) return false;
  const aliases = {Google:"谷歌",GLM:"智谱",MiniMax:"稀宇"};
  if (!normalize([e.maker,e.model,e.title,e.date,e.kind,e.modality,aliases[e.maker],e.feedback?.map(x=>x.name).join(" "),
    e.model.includes("Hailuo")?"海螺":""].join(" ")).includes(q)) return false;
  switch ($("#scope").value) {
    case "release": return e.kind === "模型发布";
    case "update": return e.kind === "服务更新";
    case "weights": return !!e.weights;
    case "ascend": return !!e.ascend;
    case "open": return ["权重开放","开放及适配"].includes(e.kind) ||
        (e.kind==="模型发布" && ["开源许可","开放权重"].includes(e.openness.status));
    default: return true;
  }
}

function heat(v) {
  if (v == null) return "background:#f3f5f6;color:#9aa5ac";
  const t = Math.min(1, Math.pow(Math.abs(v)/5, .73));
  const rgb = (v < 0 ? [8,130,100] : [198,46,65]).map(c=>Math.round(255+(c-255)*t));
  return `background:rgb(${rgb.join(",")});color:${t>.72?"white":v<0?"#014537":v>0?"#801328":"#384248"}`;
}

function median(a) {
  if (!a.length) return null;
  a.sort((x,y)=>x-y);
  const k = Math.floor(a.length/2);
  return a.length % 2 ? a[k] : (a[k-1]+a[k])/2;
}

const disclosures = Object.fromEntries(stocks.map(([s,,,date])=>[s,date]));
function mark(e,sym) {
  if (e.links[sym]) return "◆";
  if (!e.ascend || !parts[sym] || e.date < disclosures[sym]) return "";
  if (parts[sym].tier==="材料上游" && e.date < disclosures["688519"]) return "";
  return parts[sym].tier==="行业对照" ? "" : "◇";
}
function value(e, sym) {
  return $("#only").checked && !mark(e,sym) ? null : prices[sym][e.i][period];
}

function head(cols, rows) {
  const runs=[];
  for (const [,,m] of cols) {
    if(runs.at(-1)?.m===m) runs.at(-1).count++;
    else runs.push({m,count:1});
  }
  const bands=runs.map(({m,count})=>`<th colspan="${count}">${markets[m]}</th>`);
  const names = cols.map(([s,name,m])=>{
    const label = `${name}<small>${s.replace(/^(hk|us)|\.OQ$/g,"")}</small><small>${roles([s,name,m]).join(" · ")}</small>`;
    return `<th>${m==="CN"?`<button data-code="${s}">${label}</button>`:label}</th>`;
  });
  const stats = cols.map(([sym])=>{
    const values = rows.map(e=>value(e,sym)).filter(v=>v!=null);
    const v = median(values);
    return `<th style="${heat(v)}">${pct(v)}<small>${values.length} 次</small></th>`;
  });
  const [label,titles,totals]=pulseHeader(rows);
  return `<tr><th class="pin">${monthly?"月度时间线 · 事件中位数":"事件时间线"}</th>${label}${bands.join("")}</tr>
    <tr><th class="pin"><button id="sort">公告${monthly?"月份":"日期"} ${desc?"↓":"↑"}</button>　${monthly?"事件分布":"厂商 · 版本"}</th>${titles}${names.join("")}</tr>
    <tr class="stats"><th class="pin">中位数 <small>有效样本</small></th>${totals}${stats.join("")}</tr>`;
}

function renderRow(e,cols) {
  const tag = e.ascend ? (e.kind==="模型发布" ? "发布 · 昇腾" : e.kind) :
          e.kind==="模型发布" && e.weights ? "发布 · 有权重记录" : e.kind;
  const title = `<button data-i="${e.i}" title="${esc(e.model)}">
    <span>${e.date}<small class="${e.ascend?"asc":""}">${tag}</small></span>
    <span>${esc(e.title)}<small>${esc(e.maker)} · ${e.modality} · ${e.openness.status}</small></span></button>`;
  const cells = cols.map(([sym,name,m])=>{
    const v = value(e,sym), related = mark(e,sym), w = windows[m][e.i][period];
    if ($("#only").checked && !related) return '<td class="masked"></td>';
    const role = related==="◆"?"已披露关联":related?"间接观察，未核实供货":"同期对照";
    const tip = `${name}　${role}　${w?w[0]+" 至 "+w[1]:"窗口不足"}`;
    return `<td><button data-i="${e.i}" data-s="${sym}" title="${tip}" style="${heat(v)}">
      ${related?"<b>"+related+"</b>":""}${spark(e,sym,m)}<span>${pct(v)}</span></button></td>`;
  });
  return `<tr><th class="pin" scope="row">${title}</th>${pulseCells([e])}${cells.join("")}</tr>`;
}

function draw(keep=false) {
  const grid = $("#grid"), top = keep ? grid.scrollTop : 0, left = keep ? grid.scrollLeft : 0;
  const cols = columns();
  $("table").style.minWidth = "calc(var(--pin) + var(--metric) * 2 + var(--unit) * " + cols.length + ")";
  refreshFeedback();
  refreshSignals();
  let rows = events.filter(matches);
  if ($("#only").checked) rows = rows.filter(e=>cols.some(([s])=>mark(e,s)));
  if (!desc) rows.reverse();
  $("#count").textContent = (monthly?months.length+" 个月 · ":"")+rows.length+" 条事件 · "+cols.length+" 只股票";
  $("table").hidden=!cols.length;
  $("#noStocks").hidden=!!cols.length;
  $("#definition").textContent = captions[period]+(monthly?" · 月内事件中位数":"");
  $("#length").textContent = monthly?"折线：逐日中位数　n：有效事件数":"◆ 已披露关联　◇ 间接观察　折线：后 "+days()+" 日";
  for (const b of document.querySelectorAll("[data-view]"))
    b.setAttribute("aria-pressed",String((b.dataset.view==="month")===monthly));
  for (const b of document.querySelectorAll("[data-p]"))
    b.setAttribute("aria-pressed", String(Number(b.dataset.p)===period));
  $("thead").innerHTML = head(cols,rows);
  $("tbody").innerHTML = !cols.length ? "" : monthly ? renderMonths(rows,cols) : rows.length ? rows.map(e=>renderRow(e,cols)).join("") :
    `<tr><th class="pin empty">无匹配事件</th></tr>`;
  $("#sort").onclick = ()=>{ desc = !desc; draw(); };
  grid.scrollTo(left,top);
}

events.forEach((e,i)=>e.i=i);
for (const b of document.querySelectorAll("[data-p]"))
  b.onclick = ()=>{ period = Number(b.dataset.p); draw(true); };
for (const el of document.querySelectorAll("#query,#only,#scope")) el.oninput = ()=>draw();
$("#reset").onclick = ()=>{
  resetMenus();
  for (const el of document.querySelectorAll("select,#query")) el.value="";
  $("#only").checked = false;
  $("#rated").checked = false;
  feedbackPeriod=2;
  signalStage=null;
  includeNext=false;
  minHeat=community.threshold;
  risingOnly=false;
  monthly=true;
  expanded.clear();
  period=3;
  desc=true;
  draw();
};
$("tbody").onclick = ev=>{
  const el = ev.target.closest("button");
  if (el?.dataset.feedbackMonth) showFeedbackMonth(el.dataset.feedbackMonth);
  else if (el?.dataset.month) monthClick(el);
  else if (el) showDetail(Number(el.dataset.i),el.dataset.s);
};
