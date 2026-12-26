let signalStage=null, minHeat=community.threshold, risingOnly=false, includeNext=false;
const screenLabels=["全部","可比较","高热度","口碑改善","首发开放","昇腾适配"];
const signalEvents=events.filter(e=>e.signal);
const ratio=x=>x==null?"—":x.toFixed(2)+"×";
const net=x=>x==null?"未满窗口":(x>0?"+":"")+x.toFixed(2)+" pp";

function stageOf(s,threshold=minHeat,rising=risingOnly,next=includeNext){
  if(!s.stage) return 0;
  if(s.n72<threshold || (rising && !(s.acceleration>1))) return 1;
  if(s.delta<=0) return 2;
  if(!s.opened) return 3;
  return s.proof || (next&&s.next_proof)?5:4;
}

function refreshSignals(){
  $("#signals").textContent=signalStage===null?"四项筛选":"筛选 · "+screenLabels[signalStage];
  $("#signals").classList.toggle("applied",signalStage!==null);
}

function signalLine(e,settings){
  const s=e.signal, k=stageOf(s,...settings);
  const result=[s.reason,settings[1] && !(s.acceleration>1)?"讨论未加速":"热度不足",
    "口碑未改善","首发未开放","缺同日适配证据","四项命中"][k];
  const proof=s.proof?sourceLink(s.proof,"同日适配"):s.next_proof?sourceLink(s.next_proof,"次日盘前"):"";
  return `<div class="signalLine">
    <div><strong>${esc(e.title)}</strong><small>${s.date} · ${esc(e.maker)}</small></div>
    <span><small>72h 评论</small>${s.n72??"—"}</span>
    <span><small>体感变化</small>${deltaFmt(s.delta)||"—"}</span>
    <span><small>讨论增速</small>${ratio(s.acceleration)}</span>
    <span class="verdict">${result}<small>${proof||e.openness.status}</small></span>
    <span><small>整机 5 日超额</small>${net(s.x5)}</span>
    </div>`;
}

function signalDetail(s){
  const evidence=s.proof?sourceLink(s.proof,s.support):s.next_proof?
    sourceLink(s.next_proof,"9 月 11 日早盘前合入部署指南，晚于发布日。"):"未收录同日适配披露";
  return `<h3>四项筛选 · 默认门槛</h3><p>${s.reason} · 72h 评论 ${s.n72??"—"} 条 · 口碑变化 ${deltaFmt(s.delta)||"—"} 分
    · 讨论增速 ${ratio(s.acceleration)}<br>${evidence}</p>
    <p>整机组合对照 · ${s.entry||"未到观察窗口"} 起，5 / 10 / 20 日相对沪深 300：
    ${[5,10,20].map(h=>net(s["x"+h])).join("，")}</p>`;
}

$("#signals").onclick=()=>{
  let stage=signalStage??4;
  showPanel("发布后 72 小时 · 四项筛选",`<section id="signalCheck">
    <div class="criteria">
      <label>72h 评论 ≥ <input type="number" id="minimum" min="0" step="1" value="${minHeat}"></label>
      <label><input type="checkbox" id="surge" ${risingOnly?"checked":""}>仅加速 &gt; 1×</label>
      <label><input type="checkbox" id="nextOpen" ${includeNext?"checked":""}>含次日开盘前适配</label>
    </div>
    <div id="steps"></div><div id="signalRows"></div>
    <div class="commands"><button id="applySignal">在主表查看</button><button id="clearSignal">取消筛选</button></div>
    <p>独立统计全部有反馈的发布。可比较要求已满 72h、两档评分齐全、站方起点与公告相差不超过一天。热度默认 ≥ 123 条，来自本批样本中位数。口碑变化 = 72h 分 − 24h 分；增速 = 后 48h 日均评论 ÷ 首日评论。</p>
    <p>整机对照为拓维信息、神州数码、广电运通等权组合相对沪深 300 的超额（pp，百分点）。以公告与站方日期较晚者为 D，自 D+5 自然日起首个开盘算至第 5 个交易日收盘。主表按公告日计算。技术适配不代表订单。</p>
    </section>`);
  const current=()=>[Math.max(0,Math.floor(+$("#minimum").value)),$("#surge").checked,$("#nextOpen").checked];
  function paint(){
    const settings=current();
    const groups=screenLabels.map((_,i)=>signalEvents.filter(e=>stageOf(e.signal,...settings)>=i));
    $("#steps").innerHTML=groups.map((g,i)=>`<button data-step="${i}" aria-pressed="${i===stage}">
      ${screenLabels[i]}<strong>${g.length}</strong></button>`).join("");
    const rows=groups[stage];
    $("#signalRows").innerHTML=rows.length?rows.map(e=>signalLine(e,settings)).join(""):"<p>此组合没有匹配事件。</p>";
    $("#applySignal").disabled=!rows.length;
  }
  $("#steps").onclick=ev=>{
    const btn=ev.target.closest("[data-step]");
    if(btn){stage=+btn.dataset.step;paint();$("#signalRows").scrollTop=0;}
  };
  $(".criteria").oninput=paint;
  $("#applySignal").onclick=()=>{
    [minHeat,risingOnly,includeNext]=current();
    signalStage=stage;
    monthly=false;
    feedbackPeriod=1;
    $("dialog").close();
    draw();
  };
  $("#clearSignal").onclick=()=>{
    signalStage=null;
    minHeat=community.threshold;
    risingOnly=includeNext=false;
    $("dialog").close();
    draw();
  };
  paint();
};
