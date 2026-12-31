import { useEffect, useState } from 'react';
import { Database, FlaskConical, Home, TrendingUp } from 'lucide-react';

const tasks = [
  { id: 'home', label: '首页', icon: Home },
  { id: 'data', label: '数据', icon: Database },
  { id: 'trading', label: '交易', icon: TrendingUp },
  { id: 'research', label: '研究', icon: FlaskConical },
] as const;

const views = {
  home: [],
  data: [['data', '数据健康'], ['data/workspace', '工作区卫生']],
  trading: [['trading', '交易决策'], ['trading/holdings', '共享持仓']],
  research: [
    ['research', '策略与证据'], ['research/daily', '每日研究'],
    ['research/backtests', '回测实验室'], ['research/holdings', '共享持仓'],
  ],
} as const;

type Task = typeof tasks[number]['id'];
type View = 'home' | typeof views[Task][number][0];
const aliases = new Map<string, View>([
  ['overview', 'home'], ['holdings', 'trading/holdings'], ['workspace', 'data/workspace'],
  ['daily', 'research/daily'], ['backtests', 'research/backtests'],
]);

function currentView(): View {
  const url = new URL(window.location.href);
  const id = url.hash.replace(/^#\/?/, '') || url.searchParams.get('tab') || url.searchParams.get('view');
  return aliases.get(id ?? '') ?? Object.values(views).flat().find(([path]) => path === id)?.[0] ?? 'home';
}

export function useNavigation() {
  const [view, setView] = useState(currentView);
  useEffect(() => {
    function syncView() {
      const next = currentView();
      const url = new URL(window.location.href);
      if (aliases.has(url.hash.replace(/^#\/?/, '')) || url.searchParams.has('tab') || url.searchParams.has('view')) {
        url.searchParams.delete('tab');
        url.searchParams.delete('view');
        url.hash = next;
        history.replaceState(history.state, '', url);
      }
      setView(next);
    }
    syncView();
    window.addEventListener('hashchange', syncView);
    return () => window.removeEventListener('hashchange', syncView);
  }, []);
  const task = tasks.find(({ id }) => view === id || view.startsWith(`${id}/`))!.id;
  const open = (next: View) => { window.location.hash = next; };
  return { view, task, open };
}

type Navigation = ReturnType<typeof useNavigation>;

export function MainNavigation({ task, open }: Navigation) {
  return <nav className="tab-nav" aria-label="工作台视图">
    {tasks.map(({ id, label, icon: Icon }) =>
      <button key={id} aria-pressed={task === id} className={task === id ? 'tab active' : 'tab'}
        type="button" onClick={() => open(id)}><Icon size={16} aria-hidden="true" />{label}</button>)}
  </nav>;
}

export function TaskViews({ view, task, open }: Navigation) {
  return <div className="task-views" role="group" aria-label="域内视图">
    {views[task].map(([path, label]) =>
      <button key={path} type="button" aria-pressed={view === path} onClick={() => open(path)}>{label}</button>)}
  </div>;
}
