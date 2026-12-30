import { Activity, AlertTriangle, CheckCircle2, Clock3, Database, ShieldAlert, WalletCards } from 'lucide-react';
import type { HomeData } from '../contracts/home';
import './home.css';

const stateClass = (state: string) => state === 'completed' || state === 'live' || state === 'valid' ? 'passed' :
  ['failed', 'stalled', 'missing-ledger'].includes(state) ? 'blocked' : state === 'syncing' ? 'warning' : 'unknown';

function StateBadge({ state, label }: { state: string; label: string }) {
  return <span className={`status-badge ${stateClass(state)}`}>{label}</span>;
}

function ActiveMarket({ data }: { data: HomeData['activeMarketValue'] }) {
  return <section className="home-card" aria-labelledby="home-amv">
    <div className="home-card-heading"><div><p className="eyebrow">市场状态</p><h2 id="home-amv">最新 0AMV</h2></div><Database size={19} aria-hidden="true" /></div>
    {data.state === 'valid'
      ? <><strong className="home-value">{data.value?.toLocaleString('zh-CN', { maximumFractionDigits: 3 })}</strong>
        <p className="muted">实际数据截至 <b>{data.dataAsOf}</b></p><small>来源：权威序列 · 只读</small></>
      : <p className="home-empty"><AlertTriangle size={17} aria-hidden="true" />未找到有效 0AMV 记录，无法判断市场状态。缺口：{data.source}</p>}
  </section>;
}

function Holdings({ data }: { data: HomeData['holdings'] }) {
  const labels = { 'not-connected': '未接入', 'missing-ledger': '缺账本', empty: '空仓', 'pending-quote': '待核', live: '实时' };
  return <section className="home-card" aria-labelledby="home-holdings">
    <div className="home-card-heading"><div><p className="eyebrow">只读风控</p><h2 id="home-holdings">当前持仓怎么处理</h2></div><WalletCards size={19} aria-hidden="true" /></div>
    <div className="home-status-row"><StateBadge state={data.state} label={labels[data.state]} />{data.asOf && <span className="muted">结算截至 {data.asOf}</span>}</div>
    {data.issue && <p className="home-notice"><ShieldAlert size={16} aria-hidden="true" />{data.issue}</p>}
    {data.items.length
      ? <div className="holding-list">{data.items.map(item => <details key={item.code} className="holding-row">
          <summary><span><b>{item.code}</b> · {item.shares} 股</span><StateBadge state={item.quoteState} label={item.action ?? '待核'} /></summary>
          <p>{item.reason}</p><small>报价：{item.quote ?? '缺失'} · 报价时间：{item.quoteAt ?? '缺失'}</small>
        </details>)}</div>
      : <p className="muted">{data.state === 'empty' ? '正式 settled 账本为空。' : '没有可安全展示的真实在仓标的。'}</p>}
    {data.source && <small>来源：{data.source} · 计划和验证账本不作为持仓</small>}
  </section>;
}

function Sync({ data }: { data: HomeData['sync'] }) {
  const icon = data.state === 'syncing' ? <Activity className="spin" size={18} aria-hidden="true" /> :
    data.state === 'completed' ? <CheckCircle2 size={18} aria-hidden="true" /> : <Clock3 size={18} aria-hidden="true" />;
  return <section className="home-card" aria-labelledby="home-sync">
    <div className="home-card-heading"><div><p className="eyebrow">北京时间 · 日终流水线</p><h2 id="home-sync">同步与选股</h2></div>{icon}</div>
    <div className="home-status-row"><StateBadge state={data.state} label={data.label} />{data.foldedByDefault && <span className="muted">09:00–15:00 默认折叠</span>}</div>
    <p>{data.detail}</p>
    {data.displayDate && <p className="muted">当前展示结果：<b>{data.displayDate}</b>{data.candidates !== null && ` · ${data.candidates} 个候选`}</p>}
    <details><summary>查看状态依据</summary><p>行情验收、输入冻结和选股核验完成后才切换；研究或通知失败不阻塞切换。</p>
      <small>交易日：{data.tradingDay === true ? '是' : data.tradingDay === false ? '否' : '待核'} · 上次完成：{data.latestCompletedDate ?? '无'}</small>
    </details>
  </section>;
}

export function Home({ data }: { data: HomeData }) {
  return <div className="home-grid"><ActiveMarket data={data.activeMarketValue} /><Holdings data={data.holdings} /><Sync data={data.sync} /></div>;
}
