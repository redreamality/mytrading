import type { Promotion } from '../contracts/promotion';
import type { BacktestReport, DailyData, OverviewData } from '../contracts/cockpit';
import { PaperAccounts } from './PaperAccounts';
import { CandidateEvidence } from './CandidateEvidence';
import './modules.css';

export function PromotionDesk({ items, selected, choose, inspect }: {
  items: Promotion[]; selected: string; choose: (value: string) => void; inspect: (source: string) => void;
}) {
  const p = items.find(i => i.source + i.strategy === selected) ?? items[0];
  if (!p) return <p>没有可读策略或研究清单</p>;
  return <section className="section-block module">
    <div className="desk-line"><h2>策略晋级</h2>
      <select aria-label="策略版本" value={p.source + p.strategy} onChange={e => choose(e.target.value)}>
        {items.map(i => <option key={i.source + i.strategy} value={i.source + i.strategy}>
          {i.strategy} · {i.version.slice(0,8)} / {i.params.slice(0,8)} · {i.run || '当前配置'}
        </option>)}
      </select>
    </div>
    <p>{p.hypothesis || '当前策略尚无可核验的研究假设。'}</p>
    <div className="milestones">
      <div>研究资格<b>{p.stage}</b></div><div>人工决定<b>{p.history.at(-1)?.decision ?? '未核实'}</b></div>
      <div>当前配置<b>{p.configured} · {p.registered ? '已注册' : '注册待核'}</b></div>
      <div>晋级状态<b className={p.status.startsWith('待暂停') ? 'negative' : ''}>{p.status}</b></div>
    </div>
    {p.digest && !p.match && <p>与当前注册版本或配置不匹配，历史资格不沿用。</p>}
    {p.issues.map((issue,i) => <p className="gate-gap" key={i}>{issue}</p>)}
    <p>下一步：{p.status.startsWith('待暂停') ? '核对上一获批版本，独立评审停用或回退' : p.issues.length ? '复核缺口并提交独立证据' : p.status === '已启用' ? '持续观察风险' : p.status === '已批准未启用' ? '独立评审配置变更' : '由 owner 复核'}</p>
    {p.windows.length > 0 && <div className="data-table-wrap"><table className="data-table"><thead><tr>
      <th>窗口</th><th>样本</th><th>交易数</th><th>收益</th><th>最大回撤</th></tr></thead>
      <tbody>{p.windows.map((w,i) => <tr key={i}><td>{w.start} 至 {w.end}</td><td>{w.oos ? 'OOS' : '训练'}</td>
        <td>{w.trades}</td><td>{(w.gain*100).toFixed(2)}%</td><td>{(w.drawdown*100).toFixed(2)}%</td></tr>)}</tbody></table>
      <p>最差窗口收益 {(Math.min(...p.windows.map(w => w.gain))*100).toFixed(2)}%</p></div>}
    <details><summary>版本与审批记录</summary>
      <p>代码 {p.version || '未知'} · 参数 {p.params || '未知'}</p>
      <p>快照 {p.snapshot || '未知'} · 规则 {p.rules || '待定'} · 运行 {p.run || '未知'}</p>
      <small>{p.source} · {p.digest}</small><small>{p.report}</small>
      {p.history.map(h => <p key={h.at}>{h.at} · {h.owner} · {h.decision} · {h.reason} · 前版 {h.previous ?? '无'}</p>)}
    </details>
    {p.account ? <button className="secondary-button" onClick={() => inspect(p.account!)}>核对模拟持仓</button> : <p>未绑定模拟账本</p>}
  </section>;
}

export function Holdings({ data, source, choose, reports }: { reports: BacktestReport[]; data: DailyData; source: string; choose: (s: string) => void }) {
  const selected = data.accounts.filter(a => !source || a.source === source);
  return <section className="module daily-desk"><div className="desk-line"><h2>共享持仓核对</h2>
    <select aria-label="账户来源" value={source} onChange={e => choose(e.target.value)}>
      <option value="">全部账户 · 分别列示</option>
      {!selected.length && <option value={source}>{source}</option>}
      {data.accounts.map(a => <option key={a.source} value={a.source}>{a.source}</option>)}
    </select></div>
    {!selected.length && <p>未找到对应版本的账本，不使用其他账户替代。</p>}
    <PaperAccounts accounts={selected} date={data.targetDate} />
    <section className="section-block"><h3>回测成交 · 独立运行</h3>
      {!reports.length && <p>暂无回测成交记录</p>}
      {reports.map(r => <details key={r.id}><summary>{r.strategy} · {r.periodStart} 至 {r.periodEnd}</summary>
        <p>权益 {r.ledger?.equity ?? '未知'} · {r.ledger?.date ?? '日期未知'} · 最近 50 笔内 / 共 {r.ledger?.total ?? '未知'} 笔</p>
        {r.ledger?.trades.map((t,i) => <p key={i}>{t.code} · {t.shares ?? '—'} 股 · {t.buy} 买入 {t.entry ?? '—'} · {t.sell} 卖出 {t.exit ?? '—'} · 费用 {t.fee ?? '—'}</p>)}
        <small>{r.jsonPath}</small></details>)}
    </section>
  </section>;
}

export function Trading({ overview, query, setQuery }: { overview: OverviewData; query: string; setQuery: (s: string) => void }) {
  const { daily, market, decision } = overview;
  return <div className="daily-desk module"><section className="run-summary">
    <h2>交易决策 · {decision.asOf ?? '日期未知'}</h2>
    <p>选股日市场门 · {market.allowed === false ? '禁止新开仓' : market.allowed ? '允许' : '未知'} · {market.reason || market.regime || '无同日依据'}</p>
    <p>选股批次 {daily.selection.date ?? '未知'} · 拦截 {daily.selection.strategies.reduce((n,s) => n + s.filteredCount, 0)} 条 · {decision.detail}</p>
    <small>{decision.sourcePath}</small></section>
    <div className="desk-columns"><CandidateEvidence data={daily} query={query} setQuery={setQuery} />
      <PaperAccounts accounts={daily.accounts} date={daily.targetDate} /></div></div>;
}
