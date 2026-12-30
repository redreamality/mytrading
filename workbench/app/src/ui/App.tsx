import { useEffect, useState } from 'react';
import { Activity, Wallet, TrendingUp, BarChart3, CalendarDays, Database, FlaskConical, RefreshCw, ShieldAlert, LayoutDashboard, Home as HomeIcon } from 'lucide-react';
import { getPageConnection } from './connection';
import { isBacktestLabResponse, isDataHealthResponse, isOverviewData, type BacktestLabResponse, type DataHealthResponse, type OverviewData } from '../contracts/cockpit';
import { isHomeData, type HomeData } from '../contracts/home';
import { BacktestLabPanel, DataHealthPanel, OverviewPanel, ResearchPanel, WorkspacePanel } from './Panels';
import { CandidateEvidence } from './CandidateEvidence';
import { Trading, Holdings, PromotionDesk } from './Modules';
import { DailyPanel, Documents } from './DailyDesk';
import { text } from './messages';
import { Home } from './Home';

type Tab = 'home' | 'trading' | 'holdings' | 'overview' | 'daily' | 'data' | 'backtests' | 'research' | 'workspace';
const tabs: Array<{ id: Tab; label: string; icon: typeof LayoutDashboard }> = [
  { id: 'home', label: '首页', icon: HomeIcon },
  { id: 'data', label: '数据', icon: Database }, { id: 'trading', label: '交易', icon: TrendingUp },
  { id: 'research', label: '研究', icon: FlaskConical }, { id: 'holdings', label: '共享持仓', icon: Wallet },
  { id: 'overview', label: '总览', icon: LayoutDashboard }, { id: 'daily', label: '每日研究', icon: CalendarDays },
  { id: 'backtests', label: '回测实验室', icon: BarChart3 }, { id: 'workspace', label: '工作区卫生', icon: ShieldAlert },
];

export function App() {
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [home, setHome] = useState<HomeData | null>(null);
  const [health, setHealth] = useState<DataHealthResponse | null>(null);
  const [backtests, setBacktests] = useState<BacktestLabResponse | null>(null);
  const [tab, setTab] = useState<Tab>('home');
  const [failed, setFailed] = useState(false);
  const [request, setRequest] = useState(0);
  const [query, setQuery] = useState('');
  const [selected, choose] = useState('');
  const [account, setAccount] = useState('');
  const target = tab === 'daily' ? overview?.daily.targetDate : overview?.targetDate;
  useEffect(() => {
    let disposed = false;
    setFailed(false);
    void (async () => {
      const page = await getPageConnection();
      const [homeResponse, overviewResponse, healthResponse, backtestResponse] = await Promise.all([page.fetch('/api/home'), page.fetch('/api/overview'), page.fetch('/api/data-health'), page.fetch('/api/backtests')]);
      const homeValue: unknown = await homeResponse.json();
      const overviewValue: unknown = await overviewResponse.json();
      const healthValue: unknown = await healthResponse.json();
      const backtestValue: unknown = await backtestResponse.json();
      if (!homeResponse.ok || !isHomeData(homeValue) || !overviewResponse.ok || !isOverviewData(overviewValue) || !healthResponse.ok || !isDataHealthResponse(healthValue) || !backtestResponse.ok || !isBacktestLabResponse(backtestValue)) throw new Error('COCKPIT_RESPONSE_INVALID');
      if (!disposed) { setHome(homeValue); setOverview(overviewValue); setHealth(healthValue); setBacktests(backtestValue); document.title = 'mytrading 工作台'; }
    })().catch(() => { if (!disposed) setFailed(true); });
    return () => { disposed = true; };
  }, [request]);
  return <main className="app-shell">
    <header className="app-header">
      <div className="brand"><Activity size={20} aria-hidden="true" /><div><h1>mytrading 研究工作台</h1><p>日终研究与模型决策控制面</p></div></div>
      <div className="header-meta">{target ? <span className="date-chip">{tab === 'daily' ? '日终' : '目标日'} {target}</span> : null}<button className="icon-button" type="button" onClick={() => setRequest((value) => value + 1)} title="刷新扫描" aria-label="刷新扫描"><RefreshCw size={17} aria-hidden="true" /></button></div>
    </header>
    <nav className="tab-nav" aria-label="工作台视图">{tabs.map(({ id, label, icon: Icon }) => <button key={id} aria-pressed={tab === id} className={tab === id ? 'tab active' : 'tab'} type="button" onClick={() => setTab(id)}><Icon size={16} aria-hidden="true" />{label}</button>)}</nav>
    {failed ? <section className="state-panel error-panel" aria-live="polite"><ShieldAlert size={26} aria-hidden="true" /><p>{text('failure')}</p><button className="secondary-button" type="button" onClick={() => setRequest((value) => value + 1)}><RefreshCw size={15} aria-hidden="true" />重试</button></section> : !home || !overview || !health || !backtests ? <section className="state-panel" aria-live="polite"><Activity className="spin" size={25} aria-hidden="true" /><p>{text('loading')}</p></section> : <section className="content-wrap">
      {tab === 'home' && <Home data={home} />}
      {['data','trading','research','holdings'].includes(tab) && <div className="module-context">
        <span>数据 {overview.dataGate.asOf ?? '日期未知'} · {overview.dataGate.state === 'passed' && overview.dataGate.asOf === overview.daily.selection.date && health.qualityChecks.every(c => c.state === 'passed') ? '验收通过' : '输入待核'} · {overview.dataGate.detail}</span>
        <span>选股 {overview.daily.selection.date ?? '未知'} {query && ' · 筛选 ' + query}</span>
      </div>}
      {tab === 'overview' && <OverviewPanel data={overview} />}
      {tab === 'daily' && <DailyPanel data={overview.daily} query={query} setQuery={setQuery} />}
      {tab === 'data' && <DataHealthPanel data={health} />}
      {tab === 'trading' && <Trading overview={overview} query={query} setQuery={setQuery} />}
      {tab === 'holdings' && <Holdings reports={backtests.reports} data={overview.daily} source={account} choose={setAccount} />}
      {tab === 'backtests' && <BacktestLabPanel data={backtests} />}
      {tab === 'research' && <div className="daily-desk">
        <PromotionDesk items={overview.daily.promotions} selected={selected} choose={choose}
          inspect={s => { setAccount(s); setTab('holdings'); }} />
        <CandidateEvidence data={overview.daily} query={query} setQuery={setQuery} />
        <ResearchPanel data={overview.research} /><Documents data={overview.daily} />
        <BacktestLabPanel data={backtests} /></div>}
      {tab === 'workspace' && <WorkspacePanel data={overview.workspace} />}
    </section>}
  </main>;
}
