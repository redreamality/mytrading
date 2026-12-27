function archive(){
  $('stamp').textContent=`${plans[0].date} 至 ${plans[end].date} · 计划和模拟成交`;
  $('archive').innerHTML=`<div class="filters">
    <label>${svg('search')}<input type="search" id="search" placeholder="股票、日期或原因" aria-label="搜索交易记录"></label>
    <select id="filter" aria-label="操作类型"><option value="">全部操作</option><option value="buy">买入</option>
    <option value="sell">卖出</option><option value="rejected">未成交或跳过</option></select>
    <span id="total"></span><a href="trades.html" class="link" target="_blank">历史交易图集 ${svg('arrow-up-right')}</a>
    </div><div id="entries"></div>`;
  const rows=plans.flatMap((p,i)=>p.items.map(a=>({...a,i,date:p.date}))).reverse();
  function draw(){
    const value=$('filter').value, word=$('search').value.trim().toLowerCase();
    const hits=rows.filter(a=>{
      const text=[a.code,a.date,a.name,a.reason,a.status].join(' ').toLowerCase();
      const ok=value==='rejected'? a.status||a.side==='skip':(!value||a.side===value);
      return ok&&text.includes(word);
    });
    $('total').textContent=`${hits.length} 条`;
    $('entries').innerHTML=hits.map(a=>`<button class="record" data-day="${a.i}">
      <span>${a.date}<small>${actionTime(a)}</small></span>
      ${badge(a)}<b>${esc(a.name)}<small>${a.code} · ${a.qty} 股</small></b>
      <span>${esc(a.reason)}</span>
      <span>${condition(a)}<small>${a.side==='skip'?'未委托':result(a)}</small></span>
      ${svg('chevron-right')}</button>`).join('')||'<p class="blank">没有符合条件的记录</p>';
  }
  $('search').oninput=$('filter').onchange=draw;
  draw();
}
