import type { PaperAccount, PaperState } from '../contracts/evidence';

const money = (value: number | null) => value === null ? '—' :
  value.toLocaleString('zh-CN', { style: 'currency', currency: 'CNY' });

function Positions({ data }: { data: PaperState | null }) {
  if (!data) return <p className="muted">缺少快照</p>;
  return <>
    <strong>{money(data.cash)} 现金</strong>
    <p className="muted">权益 {money(data.equity)} · {data.positions.length} 个仓位</p>
    {data.positions.map((p, index) => <div key={index} className="desk-line">
      <span>{p.code} {p.strategy}</span><b>{p.shares} 股</b>
    </div>)}
  </>;
}

const verbs: Record<string, string> = { buy: '买入', sell: '卖出', reduce: '减仓', hold: '持有', skip: '跳过' };

export function PaperAccounts({ accounts, date }: { accounts: PaperAccount[]; date: string | null }) {
  return <section className="section-block">
    <h3>模拟账户</h3>
    {accounts.map(account => <article key={account.source} className="paper-row">
      <div className="desk-line">
        <b>{account.verification ? '验证账本 · 仅供核对' : '默认账本'} {account.date}</b>
        {date && account.date && date !== account.date &&
          <span className="status-badge stale">{date > account.date ? '早于日终' : '晚于日终'}</span>}
      </div>
      {account.issue && <p className="muted">{account.issue}</p>}
      {account.settled && <div className="paper-pair">
        <article><h4>实际持仓 · 已结算</h4><Positions data={account.settled} /></article>
        <article><h4>次日目标 · 未成交</h4><Positions data={account.target} />
          <small>{account.planFor?.startsWith('next_session_after_') ? `${account.date} 后首个交易日` : account.planFor}</small>
          {account.actions?.length === 0 && <p>无计划动作</p>}
          {account.actions?.map((a, index) => <details key={index}>
            <summary>{verbs[a.action] ?? a.action} {a.code} {a.shares !== null && `${a.shares} 股`}</summary>
            <p>{a.reasons.join(' ') || '未提供理由'}</p>
          </details>)}
        </article>
      </div>}
      <small>{account.source}</small>
    </article>)}
  </section>;
}
