import { useEffect, useState } from 'react';
import { Activity, BarChart3, CalendarDays, Database, FlaskConical, RefreshCw, ShieldAlert, LayoutDashboard } from 'lucide-react';
import { getPageConnection } from './connection';
import { isBacktestLabResponse, isDataHealthResponse, isOverviewData, type BacktestLabResponse, type DataHealthResponse, type OverviewData } from '../contracts/cockpit';
import { BacktestLabPanel, DataHealthPanel, OverviewPanel, ResearchPanel, WorkspacePanel } from './Panels';
import { DailyPanel } from './DailyDesk';
import { text } from './messages';

type Tab = 'overview' | 'daily' | 'data' | 'backtests' | 'research' | 'workspace';
const tabs: Array<{ id: Tab; label: string; icon: typeof LayoutDashboard }> = [
  { id: 'overview', label: '总览', icon: LayoutDashboard }, { id: 'daily', label: '每日研究', icon: CalendarDays }, { id: 'data', label: '数据健康', icon: Database },
  { id: 'backtests', label: '回测实验室', icon: BarChart3 }, { id: 'research', label: '研究中心', icon: FlaskConical }, { id: 'workspace', label: '工作区卫生', icon: ShieldAlert },
];

export function App() {
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [health, setHealth] = useState<DataHealthResponse | null>(null);
  const [backtests, setBacktests] = useState<BacktestLabResponse | null>(null);
  const [tab, setTab] = useState<Tab>('daily');
  const [failed, setFailed] = useState(false);
  const [request, setRequest] = useState(0);
  const target = tab === 'daily' ? overview?.daily.targetDate : overview?.targetDate;
  useEffect(() => {
    let disposed = false;
    setFailed(false);
    void (async () => {
      const page = await getPageConnection();
      const [overviewResponse, healthResponse, backtestResponse] = await Promise.all([page.fetch('/api/overview'), page.fetch('/api/data-health'), page.fetch('/api/backtests')]);
      const overviewValue: unknown = await overviewResponse.json();
      const healthValue: unknown = await healthResponse.json();
      const backtestValue: unknown = await backtestResponse.json();
      if (!overviewResponse.ok || !isOverviewData(overviewValue) || !healthResponse.ok || !isDataHealthResponse(healthValue) || !backtestResponse.ok || !isBacktestLabResponse(backtestValue)) throw new Error('COCKPIT_RESPONSE_INVALID');
      if (!disposed) { setOverview(overviewValue); setHealth(healthValue); setBacktests(backtestValue); document.title = 'mytrading 研究工作台'; }
    })().catch(() => { if (!disposed) setFailed(true); });
    return () => { disposed = true; };
  }, [request]);
  return <main className="app-shell">
    <header className="app-header">
      <div className="brand"><Activity size={20} aria-hidden="true" /><div><h1>mytrading 研究工作台</h1><p>日终研究与模型决策控制面</p></div></div>
      <div className="header-meta">{target ? <span className="date-chip">{tab === 'daily' ? '日终' : '目标日'} {target}</span> : null}<button className="icon-button" type="button" onClick={() => setRequest((value) => value + 1)} title="刷新扫描" aria-label="刷新扫描"><RefreshCw size={17} aria-hidden="true" /></button></div>
    </header>
    <nav className="tab-nav" aria-label="工作台视图">{tabs.map(({ id, label, icon: Icon }) => <button key={id} className={tab === id ? 'tab active' : 'tab'} type="button" onClick={() => setTab(id)}><Icon size={16} aria-hidden="true" />{label}</button>)}</nav>
    {failed ? <section className="state-panel error-panel" aria-live="polite"><ShieldAlert size={26} aria-hidden="true" /><p>{text('failure')}</p><button className="secondary-button" type="button" onClick={() => setRequest((value) => value + 1)}><RefreshCw size={15} aria-hidden="true" />重试</button></section> : !overview || !health || !backtests ? <section className="state-panel" aria-live="polite"><Activity className="spin" size={25} aria-hidden="true" /><p>{text('loading')}</p></section> : <section className="content-wrap">{tab === 'overview' && <OverviewPanel data={overview} />}{tab === 'daily' && <DailyPanel data={overview.daily} />}{tab === 'data' && <DataHealthPanel data={health} />}{tab === 'backtests' && <BacktestLabPanel data={backtests} />}{tab === 'research' && <ResearchPanel data={overview.research} />}{tab === 'workspace' && <WorkspacePanel data={overview.workspace} />}</section>}
  </main>;
}
