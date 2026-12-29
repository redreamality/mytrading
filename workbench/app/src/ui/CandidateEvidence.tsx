
import type { DailyData } from '../contracts/cockpit';
import type { SignalEvidence } from '../contracts/evidence';

const states = { succeeded: '有候选', no_signal: '无信号', blocked: '红层阻断', failed: '策略产物缺失' };
const format = (value: number | null) => value === null ? '—' : value.toFixed(2);

function Signal({ item }: { item: SignalEvidence }) {
  return <article>
    <b>{item.strategy} · 收盘 {format(item.close)}</b>
    <span> · {item.confirmed === null ? '确认状态未知' : item.confirmed ? '逐票确认' : '未通过确认'}</span>
    {item.rationale.length ? <ul>{item.rationale.map((reason, i) => <li key={i}>{reason}</li>)}</ul> : <p>缺少信号理由</p>}
  </article>;
}

export function CandidateEvidence({ data, query, setQuery }: { data: DailyData; query: string; setQuery: (s: string) => void }) {
  const { selection, evidence } = data;

  const codes = [...new Set(selection.picks.map(p => p.code))];
  const confirmed = codes.filter(code => evidence.signals.some(s => s.code === code && s.confirmed)).length;
  const visible = codes.filter(code => selection.picks.some(p => p.code === code &&
    `${p.code} ${p.name} ${p.selector}`.includes(query.trim())));
  const unmatched = evidence.signals.filter(s => !codes.includes(s.code));
  return <section className="section-block">
    <div className="desk-line">
      <h3>选股与信号 · {selection.date ?? '日期未知'}</h3>
      {selection.date && selection.date !== data.targetDate && <span className="status-badge stale">与最新日终不同日</span>}
    </div>
    <div className="desk-counts">
      <div>候选股票<b>{selection.resultPath ? codes.length : '—'}</b></div>
      <div>逐票确认<b>{selection.resultPath && !evidence.issue ? confirmed : '—'}</b></div>
      <div>研究完成<b>{evidence.researched ?? '—'}</b></div>
      <div>股票池<b>{selection.totalStocks || '—'}</b></div>
    </div>
    <details className="strategy-list">
      <summary>策略运行 · {selection.strategies.length || '暂无'} 个策略
        {selection.strategies.some(s => s.state === 'blocked') && ' · 含红层阻断'}
      </summary>
      {selection.strategies.map(s => <article key={s.id}>
        <div className="desk-line"><b>{s.id}</b><span>{states[s.state]} · 候选 {s.candidates} · 拦截 {s.filteredCount}</span></div>
        {s.gateReason && <p>{s.gateReason}</p>}
        <small>{s.elapsedSeconds === null ? '耗时未知' : `${s.elapsedSeconds} s`} · {s.path}</small>
      </article>)}
      <small>{selection.summaryPath ?? '汇总缺失或日期不符'}</small>
    </details>
    {evidence.issue && <p>{evidence.issue}</p>}
    {codes.length > 0 && <input type="search" value={query} aria-label="筛选候选"
      placeholder="搜索股票代码、名称或选择器" onChange={event => setQuery(event.target.value)} />}
    {visible.map(code => {
      const picks = selection.picks.filter(p => p.code === code);
      const signals = evidence.signals.filter(s => s.code === code);
      const document = data.documents.find(d => d.date === selection.date && d.path.endsWith(`/research_${code}.md`));
      const verified = signals.length && signals.every(s => s.confirmed) && !evidence.issue;
      return <details key={code} className="candidate">
        <summary><b>{code}　{picks[0].name}</b>
          <span className={`status-badge ${verified ? 'passed' : 'warning'}`}>
            {!signals.length ? '无同日证据' : verified ? '信号确认' : '待复核'}
          </span>
          {evidence.errors[code] && <span className="status-badge blocked">研究失败</span>}
        </summary>
        {picks.map((p, i) => <p key={i}>{p.selector} · 计划止损 {format(p.stopPrice)} · 盈亏比 {format(p.rewardRisk)} · 市值（亿元）{format(p.marketCap)}</p>)}
        {signals.map((s, i) => <Signal key={i} item={s} />)}
        {document && !evidence.errors[code] && <article><b>研究摘录 · {document.title}</b><p>{document.excerpt}</p><small>{document.path}</small></article>}
        {evidence.errors[code] && <p>{evidence.errors[code]}</p>}
      </details>;
    })}
    {!visible.length && <p>{codes.length ? '没有匹配的候选' : !selection.resultPath ? '未读取到当批候选明细' : '未读取到候选行'}</p>}
    {unmatched.map((s, i) => <details key={i}>
      <summary>{s.code} · 仅有信号，未匹配候选</summary><Signal item={s} />
    </details>)}
    <small>{selection.resultPath ?? '未找到候选 CSV'}</small>
    <small>{evidence.source}</small>
    {selection.date && <small>artifacts/automation/sync/{selection.date.replaceAll('-', '')}/research_verification.json</small>}
  </section>;
}
