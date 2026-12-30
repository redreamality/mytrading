import type { HomeData, HomeSyncState } from '../contracts/home';
import type { AutomationRun } from '../contracts/evidence';
import type { RepositoryScan } from './repository';

const dateOf = (value: unknown) => typeof value === 'string' && /^\d{4}-\d\d-\d\d$/.test(value) ? value : null;

export function buildHome(scan: RepositoryScan, now = new Date()): HomeData {
  const account = scan.daily.accounts.find(item => !item.verification) ?? null;
  const activeMarketValue = scan.activeMarketValue;
  const holdings = account?.settled
    ? account.settled.positions.length
      ? {
          state: 'pending-quote' as const, source: account.source, asOf: account.date, issue: '未发现授权实时行情源，暂不计算动作',
          items: account.settled.positions.map(position => ({
            code: position.code, shares: position.shares, cost: position.cost, action: null,
            quote: null, quoteAt: null, quoteState: 'missing' as const,
            reason: '缺少授权实时行情与报价时间；接入现有行情源后才能依据共享持仓风控判断',
          })),
        }
      : { state: 'empty' as const, source: account.source, asOf: account.date, issue: null, items: [] }
    : {
        state: account?.issue?.includes('未找到') ? 'missing-ledger' as const : 'not-connected' as const,
        source: account?.source ?? null, asOf: account?.date ?? null,
        issue: account?.issue ?? '未接入正式默认模拟账户 settled 账本', items: [],
      };
  const candidates = scan.daily.selection.strategies.reduce((sum, item) => sum + item.candidates, 0);
  const sync = buildSync(scan.daily.run, scan.daily.selection.date, candidates, now);
  return { now: now.toISOString(), activeMarketValue, holdings, sync, account };
}

function buildSync(run: AutomationRun, selectionDate: string | null, candidates: number, now: Date): HomeData['sync'] {
  const shanghai = partsInShanghai(now);
  const currentDate = `${shanghai.year}-${shanghai.month}-${shanghai.day}`;
  const foldedByDefault = shanghai.hour >= 9 && shanghai.hour < 15;
  const weekday = new Date(`${currentDate}T00:00:00Z`).getUTCDay();
  const tradingDay = weekday !== 0 && weekday !== 6;
  const holiday = run.report?.includes('休市') ?? false;
  const currentRun = run.date === currentDate;
  const complete = currentRun && run.status === 'complete' && run.completion?.task !== false;
  let state: HomeSyncState = 'unknown';
  let label = '状态待核';
  let detail = '没有足够的日终运行记录';
  if (holiday || !tradingDay) {
    state = 'holiday'; label = '休市'; detail = holiday ? '日终记录标记为休市' : '周末不运行日终同步';
  } else if (!run.date) {
    state = 'not-started'; label = '未启动'; detail = '尚未发现日终同步记录';
  } else if (complete) {
    state = 'completed'; label = '已完成'; detail = `行情验收、输入冻结和选股已完成，${candidates} 个候选`;
  } else if (currentRun && (run.status === 'failed' || run.completion?.task === false)) {
    state = 'failed'; label = '失败'; detail = '日终同步或选股未完成，保留上一完整交易日结果';
  } else if (currentRun && ['running', 'started', 'pending'].includes(run.status ?? '')) {
    state = 'syncing'; label = '同步中'; detail = '行情同步、验收冻结或选股尚未完成，保留上一完整交易日结果';
  } else if (currentRun && shanghai.hour >= 18) {
    state = 'stalled'; label = '停滞'; detail = '任务长时间没有完成记录，保留上一完整交易日结果';
  } else {
    state = 'not-started'; label = '未启动'; detail = '今日日终任务尚未启动，展示上一完整交易日结果';
  }
  return {
    state, label, detail, displayDate: complete ? currentDate : selectionDate,
    latestCompletedDate: complete ? currentDate : selectionDate, selectionDate,
    candidates: complete || selectionDate ? candidates : null, foldedByDefault, tradingDay,
  };
}

function partsInShanghai(value: Date) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23',
  }).formatToParts(value);
  const get = (type: string) => parts.find(item => item.type === type)?.value ?? '00';
  return { year: get('year'), month: get('month'), day: get('day'), hour: Number(get('hour')) };
}
