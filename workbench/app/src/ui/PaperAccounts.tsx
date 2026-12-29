import type { PaperAccount, PaperState } from '../contracts/evidence';

const money = (value: number | null) => value === null ? '—' :
  value.toLocaleString('zh-CN', { style: 'currency', currency: 'CNY' });

function Positions({ data }: { data: PaperState | null }) {
  if (!data) return <p className="muted">缺少快照</p>;
  return <>
    <strong>{money(data.cash)} 现金</strong>
    <p className="muted">权益 {money(data.equity)} · {data.positions.length} 个仓位</p>
    {data.positions.map((p, index) => <div key={index} className="desk-line">
      <span>{p.code} {p.strategy} · 成本 {money(p.cost)}</span><b>{p.shares} 股</b>
    </div>)}
  </>;
}

const verbs: Record<string, string> = { buy: '买入', sell: '卖出', trim: '减仓', reduce: '减仓', hold: '持有', skip: '跳过' };

const reasons: Record<string,string> = {
  suspended: '停牌', limit_up: '涨停', limit_down: '跌停', capacity: '持仓或席位限制',
  insufficient_cash: '可用现金不足', cash_reduced: '资金不足，部分成交', filled: '全部成交',
};

export function PaperAccounts({ accounts, date }: { accounts: PaperAccount[]; date: string | null }) {
  return <section className="section-block">
    <h3>模拟账户</h3>
    {accounts.map(account => <article key={account.source} className="paper-row">
      <div className="desk-line">
        <b>{account.verification ? '验证账本 · 仅供核对' : account.source.includes('/accounts/') ? account.source.split('/')[3] : '默认账本'} {account.date}</b>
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
      {account.trail && <details className="trail">
        <summary>结算轨迹 · {account.trail.days.length} 个交易日 · 最后可信日 {account.trail.days.at(-1)?.date ?? '未知'}</summary>
        {account.trail.issue && <p className="negative">待核 · {account.trail.issue}</p>}
        {[...account.trail.days].reverse().map(day => <article key={day.plan}>
          <b>{day.date} · 权益 {money(day.equity)} · 现金 {money(day.cash)}</b>
          <small>计划 ID {day.plan}</small>
          {day.executions.map((o,i) => <p key={i}>{o.code} {verbs[o.action]} · 成交 {o.filled}/{o.requested} 股 ·
            价格 {money(o.price)} · 费用 {money(o.fee)} · 现金变化 {money(o.delta)} · {reasons[o.reason] ?? o.reason}</p>)}
          {!day.executions.length && <p>无待执行订单</p>}
        </article>)}
      </details>}
      <small>{account.source}</small>
    </article>)}
  </section>;
}
