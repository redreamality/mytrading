const actionTime=a=>a.time==='开盘'?'09:15–09:25':'14:57–15:00';
const result=a=>a.fill!=null?`¥${cash(a.fill)}${a.net==null?'':` · ${diff(a.net)}`}`:a.status||'等待成交';
const condition=a=>a.side==='buy'?`限价 ¥${cash(a.limit)}`:a.side==='skip'?'不下单':`${a.time}价 > ¥${cash(a.floor)}`;
const badge=a=>`<span class="side ${a.side}">${label[a.side]}</span>`;
const fact=(title,v,n)=>`<div><span>${title}</span><strong>${v}</strong><small>${n}</small></div>`;
function instruction(a){
  const detail=a.side==='sell'?`买入 ¥${cash(a.cost)}${a.white?' · 白线 ¥'+cash(a.white):''} · 近跌停顺延`:
               a.side==='buy'?`开盘未成交不追${a.white?' · 白线 ¥'+cash(a.white):''}`:'';
  return `<div class="ticket">
    <div>${badge(a)}<small>${actionTime(a)}</small></div>
    <div><b>${esc(a.name)}</b><small>${a.code} · ${a.qty} 股</small></div>
    <div><b>${condition(a)}</b><small>前收 ¥${cash(a.ref)}</small></div>
    <div>${esc(a.reason)}<small>${detail}</small></div>
    <div>${a.side==='skip'?'未委托':result(a)}<small>${a.fill!=null?'模拟成交':'委托状态'}</small></div>
  </div>`;
}
function download(){
  const p=plans[index];
  const rows=[['计划日','信号日','0AMV日期','时间','方向','代码','名称','股数','前收','价格条件','原因']];
  for(const a of p.items) rows.push([p.date,p.signal,p.source,actionTime(a),label[a.side],a.code,a.name,
    a.qty,a.ref,condition(a),a.reason]);
  if(!p.items.length) rows.push([p.date,p.signal,p.source,'','空仓','','','','','',whyEmpty(p)]);
  const csv=rows.map(row=>row.map(v=>`"${String(v??'').replaceAll('"','""')}"`).join(',')).join('\r\n');
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob(['\uFEFF'+csv],{type:'text/csv;charset=utf-8'}));
  link.download=`隔日计划-${p.date}.csv`;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
function whyEmpty(p){
  if(p.check) return p.check;
  if(p.down>=.85) return '达到普跌线，但没有满足条件的候选。';
  return `合格股票中 ${pct(p.down)} 下跌，距 85% 开仓线还差 ${((.85-p.down)*100).toFixed(2)} 个百分点。`;
}
