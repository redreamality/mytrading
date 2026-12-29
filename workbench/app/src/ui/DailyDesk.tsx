import { useState } from 'react';
import type { DailyData } from '../contracts/cockpit';
import type { AutomationRun } from '../contracts/evidence';
import { CandidateEvidence } from './CandidateEvidence';
import { PaperAccounts } from './PaperAccounts';
import './daily-desk.css';

const stageNames: Record<string, string> = {
  sync: '行情同步', active_market: '市场状态', freeze_inputs: '输入冻结', selection: '选股',
  research: '研究', report: '报告', feishu: '飞书',
};
const statuses: Record<string, string> = {
  ok: '成功', complete: '完成', running: '进行中', report_ready: '报告就绪',
  failed: '失败', pending: '待处理', unknown: '未知',
};
const outcome = (value?: boolean | null) => value == null ? '未知' : value ? '完成' : '未完成';

function Run({ run }: { run: AutomationRun }) {
  const base = `artifacts/automation/sync/${run.date?.replaceAll('-', '')}`;
  const lines = run.report?.split('\n').filter(line => line.trim());
  return <section className="run-summary">
    <div className="desk-line">
      <div>
        <p className="eyebrow">最新日终记录</p>
        <h2>{lines?.[0]?.replace(/^# /, '') || run.date || '暂无日终记录'}</h2>
      </div>
      <span className={`status-badge ${run.status === 'complete' ? 'passed' : run.status === 'failed' ? 'blocked' : 'unknown'}`}>
        {run.status ? statuses[run.status] ?? run.status : '状态缺失或日期不符'}
      </span>
    </div>
    {lines?.[0]?.endsWith(' 休市') && <p>{lines[1]}</p>}
    <div className="run-phases">
      {run.stages.map(stage => <div key={stage.id}>
        <span>{stageNames[stage.id] ?? stage.id}阶段</span>
        <b className={stage.status === 'failed' ? 'negative' : ''}>{statuses[stage.status] ?? stage.status}</b>
        {stage.seconds !== null && <span>{stage.seconds} s</span>}
      </div>)}
      {!run.stages.length && <span>无阶段记录</span>}
    </div>
    <div className="desk-line">
      <span>任务{outcome(run.completion?.task)} · 通知{outcome(run.completion?.delivery)}
        {run.completion?.degraded && ' · 降级运行'}</span>
      {run.date && <details>
        <summary>运行证据</summary>
        <p>{lines?.slice(1).join('\n') || '缺少同日报告'}</p>
        <small>{run.source}</small>
        <small>{base}/completion_verification.json</small>
        <small>{base}/run_report.md</small>
      </details>}
    </div>
  </section>;
}

export function Documents({ data }: { data: DailyData }) {
  const [query, setQuery] = useState('');
  const { research, documents } = data;
  const visible = documents.filter(d => `${d.date ?? ''} ${d.title} ${d.path} ${d.excerpt}`
    .toLowerCase().includes(query.trim().toLowerCase()));
  return <section className="section-block">
    <h3>研究文档 · {documents.length}</h3>
    {research.path ? <details>
      <summary>选股日研究 · {research.title || research.date}</summary>
      {research.conclusions.map((c, i) => <p key={i}><b>{c.heading}</b> {c.text}</p>)}
      {research.uncertainties.map((line, i) => <p key={i}>不确定性：{line}</p>)}
      <small>{research.path}</small>
    </details> : <p className="muted">未找到选股日的公司研究汇总。</p>}
    <input type="search" value={query} placeholder="搜索标题、路径、日期或摘要" aria-label="搜索研究文档"
      onChange={event => setQuery(event.target.value)} />
    <div className="document-list">
      {visible.map(d => <details key={d.path}>
        <summary>{d.title}<small>{d.date ?? '日期未知'} · {d.path}</small></summary>
        <p>{data.evidence.errors[d.path.match(/research_(\d{6})\.md$/)?.[1] ?? ''] || d.excerpt || '没有可读摘录'}</p>
      </details>)}
      {!visible.length && <p>{documents.length ? '没有匹配的文档' : '暂无研究文档'}</p>}
    </div>
  </section>;
}

export function DailyPanel({ data, query, setQuery }: { data: DailyData; query: string; setQuery: (s: string) => void }) {
  return <div className="daily-desk">
    <Run run={data.run} />
    <div className="desk-columns">
      <CandidateEvidence data={data} query={query} setQuery={setQuery} />
      <div>
        <PaperAccounts accounts={data.accounts} date={data.targetDate} />
        <Documents data={data} />
      </div>
    </div>
  </div>;
}
