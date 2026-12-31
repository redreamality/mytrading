import { useState } from 'react';
import { Activity, AlertTriangle, CheckCircle2, ChevronRight, Clock3, ShieldAlert, WalletCards } from 'lucide-react';
import type { HomeData } from '../contracts/home';
import type { OverviewData } from '../contracts/cockpit';
import { holdingAction, marketChange, marketRisk, promotionSummary } from './home-insights';
import { OverviewPanel } from './Panels';
import './home.css';

const stateClass = (state: string) => state === 'completed' || state === 'live' || state === 'valid' ? 'passed' :
  ['failed', 'stalled', 'missing-ledger'].includes(state) ? 'blocked' : state === 'syncing' ? 'warning' : 'unknown';

function StateBadge({ state, label }: { state: string; label: string }) {
  return <span className={`status-badge ${stateClass(state)}`}>{label}</span>;
}

const price = (value: number) => value.toLocaleString('zh-CN', { maximumFractionDigits: 3 });

function ActiveMarket({ data, overview }: { data: HomeData['activeMarketValue']; overview: OverviewData }) {
  const { market, selection } = overview;
  const gateDate = market.sourceDate ?? selection.asOf;
  return <section className="home-card home-market" aria-labelledby="home-amv">
    <div>
      <h2 id="home-amv">最新 0AMV</h2>
      {data.state === 'valid' && data.value !== null
        ? <><strong className="home-value">{marketChange(data)}</strong>
          <small className="market-values">
            <span>权威序列 · {data.dataAsOf} 收盘 {price(data.value)}</span>
            {data.previous && <span>{data.previous.date} 前收 {price(data.previous.close)}</span>}
          </small></>
        : <p className="home-empty"><AlertTriangle size={17} aria-hidden="true" />未找到有效 0AMV 记录，无法比较前收。</p>}
    </div>
    <div className="market-risk">
      <h3>市场风险</h3>
      <p>{marketRisk(data, overview)}</p>
      {selection.asOf && market.allowed !== null && (selection.asOf !== data.dataAsOf || gateDate !== data.dataAsOf) &&
        <small>{selection.asOf} 选股{market.allowed ? '允许' : '阻断'}新开仓 · 红层依据 {gateDate}，与最新行情不同步</small>}
    </div>
  </section>;
}

function Holdings({ data }: { data: HomeData['holdings'] }) {
  const labels = { 'not-connected': '未接入', 'missing-ledger': '缺账本', empty: '空仓', 'pending-quote': '待核', live: '实时' };
  return <section className="home-card" aria-labelledby="home-holdings">
    <div className="home-card-heading"><h2 id="home-holdings">当前持仓怎么处理</h2><WalletCards size={19} aria-hidden="true" /></div>
    <div className="home-status-row"><StateBadge state={data.state} label={labels[data.state]} />{data.asOf && <span className="muted">结算截至 {data.asOf}</span>}</div>
    {data.issue && <p className="home-notice"><ShieldAlert size={16} aria-hidden="true" />{data.issue}</p>}
    {data.items.length > 0 && <div className="holding-list">{data.items.map(item => {
      const action = holdingAction(item);
      const tone = action === '保留' ? 'passed' : ['止损', '卖出'].includes(action) ? 'blocked' : 'warning';
      return <details key={item.code} className="holding-row">
        <summary><span><b>{item.code}</b> · {item.shares} 股</span><span className={`status-badge ${tone}`}>{action}</span></summary>
        <p>{item.reason || '缺少风控依据'}</p><small>报价：{item.quote ?? '缺失'} · 报价时间：{item.quoteAt ?? '缺失'}</small>
      </details>;
    })}</div>}
    <small>只看默认模拟账户的已结算持仓。计划和验证账本不作为持仓。</small>
  </section>;
}

function Sync({ data, overview }: { data: HomeData['sync']; overview: OverviewData }) {
  const [expanded, setExpanded] = useState<boolean>();
  const visible = expanded ?? !data.foldedByDefault;
  const icon = data.state === 'syncing' ? <Activity className="spin" size={18} aria-hidden="true" /> :
    data.state === 'completed' ? <CheckCircle2 size={18} aria-hidden="true" /> : <Clock3 size={18} aria-hidden="true" />;
  return <section className="home-card" aria-labelledby="home-sync">
    <div className="home-card-heading"><h2 id="home-sync">同步与选股</h2>{icon}</div>
    <div className="home-status-row">
      <StateBadge state={data.state} label={data.label} />
      <button className="selection-switch" type="button" aria-expanded={visible}
        aria-controls="selection-detail" onClick={() => setExpanded(!visible)}>
        日终进度 · 北京时间<ChevronRight size={14} aria-hidden="true" />
      </button>
    </div>
    <div id="selection-detail" hidden={!visible}>
      <p>{data.detail}</p>
      {data.displayDate && <small>选股批次 {data.displayDate}
        {data.state !== 'completed' && data.candidates !== null && ` · ${data.candidates} 个候选`}</small>}
    </div>
    <a className="promotion-summary" href="#research">
      <span><b>策略晋级</b>{promotionSummary(overview.daily.promotions)}</span>
      <ChevronRight size={16} aria-hidden="true" />
    </a>
  </section>;
}

export function Home({ data, overview }: { data: HomeData; overview: OverviewData }) {
  return <>
    <div className="home-grid">
      <ActiveMarket data={data.activeMarketValue} overview={overview} />
      <Holdings data={data.holdings} />
      <Sync data={data.sync} overview={overview} />
    </div>
    <details className="evidence-details">
      <summary>查看收盘决策、模型组合与日终链路</summary>
      <p className="muted">交易日：{data.sync.tradingDay === true ? '是' : data.sync.tradingDay === false ? '否' : '待核'} ·
        上次完成：{data.sync.latestCompletedDate ?? '无'}。行情验收、输入冻结和选股核验完成后才切换；研究或通知失败不阻塞切换。</p>
      <OverviewPanel data={overview} />
    </details>
  </>;
}
