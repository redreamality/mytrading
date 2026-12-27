let feedbackPeriod=2, peakComments=1;
const pulseLabels=["24h","72h","7天"];
const numberFmt=new Intl.NumberFormat("zh-CN");
const scoreFmt=n=>n==null?"—":n.toFixed(1);
const deltaFmt=n=>n==null?"":(n>0?"+":"")+n.toFixed(1);
const ongoing=(v,k)=>v.progress && Number(v.progress.slice(2))<[1,3,7][k];

function feedbackStats(source,read){
  const records=source.map(read);
  const scored=records.filter(x=>x.score!=null);
  return {score:median(scored.map(x=>x.score)),n:scored.length,
    sum:records.reduce((s,x)=>s+x.sum,0),delta:median(scored.map(x=>x.delta).filter(x=>x!=null)),
    live:records.some(x=>x.live),offset:records.some(x=>x.offset)};
}

function refreshFeedback(){
  for(const b of document.querySelectorAll("[data-feedback]"))
    b.setAttribute("aria-pressed",String(+b.dataset.feedback===feedbackPeriod));
  for(const e of events) e.pulse=feedbackStats(e.feedback||[],v=>{
    const [score,sum]=v.points[feedbackPeriod], base=v.points[0][0];
    return {score,sum,delta:score==null||base==null?null:score-base,
      live:ongoing(v,feedbackPeriod),offset:Math.abs(v.offset)>1};
  });
}

function pulseHeader(rows){
  const list=rows.filter(e=>e.feedback);
  const p=feedbackStats(list,e=>e.pulse);
  const totals={};
  for(const e of list){
    const key=monthly?monthId(e):e.i;
    totals[key]=(totals[key]||0)+e.pulse.sum;
  }
  peakComments=Math.max(1,...Object.values(totals));
  return [
    `<th class="feedbackBand" colspan="2">社区 · 首 ${pulseLabels[feedbackPeriod]}</th>`,
    '<th class="rating">体感分<small>满分 100</small></th><th class="buzz">热度<small>评论数</small></th>',
    `<th class="rating">${scoreFmt(p.score)}<small>${p.n} 次</small></th>
    <th class="buzz">${list.length?numberFmt.format(p.sum):"—"}<small>合计</small></th>`];
}

function pulseCells(rows,key){
  const list=rows.filter(e=>e.feedback);
  if(!list.length){
    const blank=rows.length?"—":"";
    return `<td class="rating">${blank}</td><td class="buzz">${blank}</td>`;
  }
  const p=feedbackStats(list,e=>e.pulse);
  const flag=p.live?"进行中":p.offset?"日期差*":"";
  const trend=feedbackPeriod===0?"首日":p.delta==null?"无首日分":deltaFmt(p.delta)+" 分";
  const sub=key?p.n+"/"+rows.length+" 次":p.score==null?"缺分":trend;
  const attrs=key?`data-feedback-month="${key}"`:`data-i="${rows[0].i}"`;
  const tip=key?`体感分覆盖 ${p.n} / ${rows.length} 条事件`:"体感变化相对首 24 小时";
  const note=[tip,p.live?"含观察中的版本":"",p.offset?"站方起点与公告相差超过一天":""].filter(Boolean).join("；");
  const width=p.sum?Math.max(3,100*p.sum/peakComments):0;
  const shade=p.score==null?0:p.score/100*.38;
  return `<td class="rating"><button ${attrs} title="${note}" style="background:rgba(66,132,212,${shade})">
      ${scoreFmt(p.score)}<small>${sub}</small>${flag?"<small>"+flag+"</small>":""}</button></td>
    <td class="buzz"><button ${attrs} title="${p.sum} 条评论 · ${note}">${numberFmt.format(p.sum)}
      <span><i style="width:${width}%"></i></span></button></td>`;
}

for(const b of document.querySelectorAll("[data-feedback]"))
  b.onclick=()=>{feedbackPeriod=+b.dataset.feedback;draw(!$("#rated").checked);};
$("#rated").onchange=()=>draw();

function feedbackDetail(e){
  if(!e.feedback) return "";
  return e.feedback.map(v=>{
    const gap=v.offset?` · ${v.offset>0?"晚":"早"} ${Math.abs(v.offset)} 天`:"";
    const cells=v.points.map(([score,n],k)=>{
      const phase=ongoing(v,k)?" · "+v.progress:"";
      return `<div class="${k===feedbackPeriod?"chosen":""}">${pulseLabels[k]}${phase}
        <strong>${scoreFmt(score)}</strong>${numberFmt.format(n)} 条</div>`;
    });
    return `<h3>${sourceLink(v.url,v.name)}</h3><p>社区起点 ${v.date}${gap} · 公告 ${e.date}</p>
      <div class="scorePath">${cells.join("")}</div>${v.note?"<p>"+esc(v.note)+"</p>":""}`;
  }).join("");
}

function showFeedbackMonth(key){
  const rows=monthGroups.get(key).filter(e=>e.feedback);
  showPanel(key+" · 发布体感",rows.map(feedbackDetail).join(""));
}

$("#feedbackInfo").onclick=()=>{
  const matched=events.flatMap(e=>e.feedback||[]);
  const gap=matched.filter(v=>Math.abs(v.offset)>1).map(v=>esc(v.name)+"（"+(v.offset>0?"+":"")+v.offset+" 天）");
  showPanel("发布体感与评论热度",
    `<p>${sourceLink(community.source,"isaidumber.today 首周横评")} · ${sourceLink("https://isaidumber.today/zh/methodology","评分方法")}
      <br>${community.updated.slice(0,16).replace("T"," ")} UTC · 已匹配 ${matched.length} 个版本 / ${events.filter(e=>e.feedback).length} 场发布</p>
    <p>体感分来自公开社区体验反馈，热度为该版本累计评论数，跨版本可能重复。分数空白不计入中位数。无站方记录时不当作零评论。</p>
    <p>社区按站方记录的首 24 小时、72 小时和 7 个自然日统计。进行中为快照时的阶段值。股票按公告后交易日统计。体感包含事后信息，不代表公告时已知。</p>
    <p>同场发布多款模型时取版本分中位数。月度与表头取事件分中位数、加总评论数，含进行中记录。涨降分相对同版本首日；热度条按筛选后最大值缩放。</p>
    <p>* 站方起点与公告相差超过一天的版本仍按公告月归类：${gap.join("、")||"无"}。</p>`+
    (community.unmatched.length?"<p>未纳入时间线："+community.unmatched.map(v=>sourceLink(v.url,v.name)).join("、")+"</p>":""));
};
