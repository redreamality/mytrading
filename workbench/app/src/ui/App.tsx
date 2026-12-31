import { useEffect, useState } from 'react';
import { Activity, RefreshCw, ShieldAlert } from 'lucide-react';
import { getPageConnection } from './connection';
import { isBacktestLabResponse, isDataHealthResponse, isOverviewData, type BacktestLabResponse, type DataHealthResponse, type OverviewData } from '../contracts/cockpit';
import { isHomeData, type HomeData } from '../contracts/home';
import { BacktestLabPanel, DataHealthPanel, ResearchPanel, WorkspacePanel } from './Panels';
import { MainNavigation, TaskViews, useNavigation } from './Navigation';
import { Trading, Holdings, PromotionDesk } from './Modules';
import { DailyPanel } from './DailyDesk';
import { text } from './messages';
import { Home } from './Home';

export function App() {
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [home, setHome] = useState<HomeData | null>(null);
  const [health, setHealth] = useState<DataHealthResponse | null>(null);
  const [backtests, setBacktests] = useState<BacktestLabResponse | null>(null);
  const navigation = useNavigation();
  const { view, open } = navigation;
  const [failed, setFailed] = useState(false);
  const [request, setRequest] = useState(0);
  const [query, setQuery] = useState('');
  const [selected, choose] = useState('');
  const [account, setAccount] = useState('');
  const daily = view === 'research/daily';
  const target = daily ? overview?.daily.targetDate : overview?.targetDate;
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
      <div className="brand"><Activity size={20} aria-hidden="true" /><h1>mytrading 工作台</h1></div>
      <div className="header-meta">{target && <span className="date-chip">{daily ? '日终' : '目标日'} {target}</span>}<button className="icon-button" type="button" onClick={() => setRequest((value) => value + 1)} title="刷新扫描" aria-label="刷新扫描"><RefreshCw size={17} aria-hidden="true" /></button></div>
    </header>
    <MainNavigation {...navigation} />
    {failed ? <section className="state-panel error-panel" aria-live="polite"><ShieldAlert size={26} aria-hidden="true" /><p>{text('failure')}</p><button className="secondary-button" type="button" onClick={() => setRequest((value) => value + 1)}><RefreshCw size={15} aria-hidden="true" />重试</button></section> : !home || !overview || !health || !backtests ? <section className="state-panel" aria-live="polite"><Activity className="spin" size={25} aria-hidden="true" /><p>{text('loading')}</p></section> : <section className="content-wrap">
      {view === 'home' ? <Home data={home} overview={overview} /> : <>
        <TaskViews {...navigation} />
        <div className="module-context">
          <span>数据 {overview.dataGate.asOf ?? '日期未知'} · {overview.dataGate.state === 'passed' && overview.dataGate.asOf === overview.daily.selection.date && health.qualityChecks.every(c => c.state === 'passed') ? '验收通过' : '输入待核'} · {overview.dataGate.detail}</span>
          <span>选股 {overview.daily.selection.date ?? '未知'} {query && ' · 筛选 ' + query}</span>
        </div>
      </>}
      {view === 'data' && <DataHealthPanel data={health} />}
      {view === 'data/workspace' && <WorkspacePanel data={overview.workspace} />}
      {view === 'trading' && <Trading overview={overview} query={query} setQuery={setQuery} />}
      {(view === 'trading/holdings' || view === 'research/holdings') &&
        <Holdings reports={backtests.reports} data={overview.daily} source={account} choose={setAccount} />}
      {daily && <DailyPanel data={overview.daily} query={query} setQuery={setQuery} />}
      {view === 'research/backtests' && <BacktestLabPanel data={backtests} />}
      {view === 'research' && <div className="daily-desk">
        <PromotionDesk items={overview.daily.promotions} selected={selected} choose={choose}
          inspect={s => { setAccount(s); open('research/holdings'); }} />
        <ResearchPanel data={overview.research} />
      </div>}
    </section>}
  </main>;
}
