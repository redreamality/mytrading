function evidence(){
  $('stamp').textContent='普跌反弹 · 2020-01 至 2026-12-15 · 历史模拟';
  const p=DATA.payoff.find(x=>x.period==='all');
  const rows=DATA.payoff.map(x=>`<tr><td>${{dev:'2020 至 2024',review:'2025 至 2026',all:'全期'}[x.period]}</td>
    <td>${x.n}</td><td>${pct(x.win)}</td><td>${x.payoff.toFixed(2)}</td>
    <td>${diff(x.net)}</td><td>${diff(x.stress)}</td><td>${diff(x.without_top3)}</td></tr>`).join('');
  const years=DATA.years.map(y=>`<tr><td>${y.year}</td><td>${y.count}</td><td>${diff(y.gain)}</td>
    <td>${diff(y.dd)}</td><td>${diff(y.double)}</td><td>${diff(y.close)}</td></tr>`).join('');
  $('test').innerHTML=`<div class="facts">
    ${fact('每轮平均盈利',diff(p.avg_win),'同日买入合并核算')}
    ${fact('每轮平均亏损',diff(-p.avg_loss),'最差一轮 '+diff(p.worst))}
    ${fact('平均盈亏比',p.payoff.toFixed(2),'盈亏平衡胜率 '+pct(p.breakeven))}
    ${fact('最长连亏',p.losing_streak+' 轮','最好一轮 '+diff(p.best))}</div>
    <div class="headline"><h2>每轮投入的净收益</h2><a href="trades.html" target="_blank" class="link">历史交易图集 ${svg('arrow-up-right')}</a></div>
    <div class="scroll"><table><thead><tr><th>期间</th><th>轮数</th><th>胜率</th><th>盈亏比</th>
    <th>平均净收益</th><th>双倍成本</th><th>去前三轮</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="note">全期 184 笔单票胜率 48.91%。复核期只有 27 轮，同日未命中股票的平均收益为 +1.15%，选股优势仍待验证。</p>
    <div class="headline"><h2>模拟账户</h2><span>每年重置 10 万元 · 单笔 2 万元</span></div>
    <div class="scroll"><table><thead><tr><th>年度</th><th>成交笔数</th><th>账户收益</th><th>最大回撤</th>
    <th>双倍成本</th><th>固定收盘卖</th></tr></thead><tbody>${years}</tbody></table></div>
    <p class="note">买入日从上方触及前一日 BBI，或最新可见的 0AMV 由多转空，下一交易日开盘退出；否则收盘退出。卖出受阻时顺延。历史成交使用前复权日线。</p>`;
}
