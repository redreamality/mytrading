function display(){
  const p=plans[index], latest=index===end;
  $('date').value=p.date;
  $('prev').disabled=index===0;
  $('next').disabled=$('latest').disabled=latest;
  $('stamp').textContent=`${latest?(DATA.estimated?'预计交易日':'最新计划'):'历史回放'} · 行情截至 ${p.signal} · 0AMV 截至 ${p.source||'缺失'}`;
  const now=new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Shanghai'});
  const warnings=[p.check];
  if(latest && p.date<now) warnings.push('计划日期已过，更新行情后重新生成。');
  if(warnings.some(Boolean)){
    $('warning').hidden=false;
    $('warning').textContent=warnings.filter(Boolean).join(' · ');
  }
  const regime={bull:'多头',bear:'空头',unknown:'未知'}[p.regime];
  $('facts').innerHTML= fact('下跌占比',pct(p.down),`${p.eligible.toLocaleString()} 只合格股票`)+
    fact('0AMV 活跃市值',`${regime} <em>${p.change==null?'缺失':diff(p.change)}</em>`,'首次转空时提前退出')+
    fact('可用现金',`¥${cash(p.cash)}`,'开盘前 · 初始 10 万元')+
    fact('模拟持仓',`${p.count} <em>/ 5 席</em>`,`市值 ¥${cash(p.value)}`);
  const n=side=>p.items.filter(a=>a.side===side).length;
  $('counts').textContent=`买入 ${n('buy')}　卖出 ${n('sell')}　跳过 ${n('skip')}`;
  const history=plans.slice(0,index).map((day,i)=>({...day,i})).filter(d=>d.items.length).reverse();
  const last=history[0];
  const past=last?`<button class="link" data-day="${last.i}">查看 ${last.date.slice(5)} 指令 ${svg('arrow-right')}</button>`:'';
  $('actions').innerHTML=p.items.length?p.items.map(instruction).join(''):
    `<div class="empty">${svg('circle-pause')}<div><b>${p.check?'暂停开仓':'空仓等待'}</b><p>${whyEmpty(p)}</p></div>${past}</div>`;
  $('recent').innerHTML=history.slice(0,5).map(d=>`<button class="recent" data-day="${d.i}">
    <span>${d.date.slice(5)}</span>${badge(d.items[0])}
    <b>${d.items.map(a=>esc(a.name)).join('、')}</b>${svg('chevron-right')}</button>`).join('')||'<p>暂无历史操作</p>';
  breadth();
}
function breadth(){
  const list=plans.slice(Math.max(0,index-29),index+1);
  const x=i=>12+i*16;
  const y=p=>188-p.down*164;
  const grid=[.25,.5,.85].map(v=>`<line x1="0" x2="487" y1="${188-v*164}" y2="${188-v*164}" stroke="${v===.85?'#c67719':'#dee5eb'}" stroke-dasharray="4 3"/>
    <text x="491" y="${192-v*164}" fill="${v===.85?'#975716':'#667689'}">${v*100}%</text>`);
  const bars=list.map((p,i)=>`<g><title>${p.signal} · ${pct(p.down)}</title>
    <rect x="${x(i)-5}" y="${y(p)}" width="10" height="${188-y(p)}" rx="2"
    fill="${p.down>=.85?'#cb7725':i===list.length-1?'#0b7566':'#92c9bd'}"/>
    ${i%7===0?`<text x="${x(i)-8}" y="210" fill="#657481">${p.signal.slice(5)}</text>`:''}</g>`);
  $('chart').innerHTML=`<svg role="img" aria-label="近期市场下跌占比，橙色为达到普跌线" viewBox="0 0 526 219">
    ${grid.join('')}${bars.join('')}</svg>`;
  $('caption').textContent=`${list.filter(d=>d.down>=.85).length} 次达到普跌线 · 下跌比例仅统计当日合格股票`;
}
