import type { DatabaseSync } from 'node:sqlite';
import type { BacktestLabResponse, DataHealthResponse, HealthState, OverviewData, ResearchCard } from '../contracts/cockpit';
import type { BacktestScan, RepositoryScan } from './repository';
import { buildDaily } from './daily-cockpit';

type JsonObject = Record<string, unknown>;
type StrategyRecommendation = '优先继续' | '继续观察' | '暂不推荐' | '无有效信号';
const text = (value: unknown, fallback = '') => typeof value === 'string' ? value : fallback;
const number = (value: unknown, fallback = 0) => typeof value === 'number' && Number.isFinite(value) ? value : fallback;
const object = (value: unknown): JsonObject => value !== null && typeof value === 'object' && !Array.isArray(value) ? value as JsonObject : {};
const dateOf = (value: unknown) => typeof value === 'string' && /^\d{4}-?\d{2}-?\d{2}$/.test(value) ? value.replace(/^(\d{4})(\d{2})(\d{2})$/, '$1-$2-$3') : null;

export function buildOverview(database: DatabaseSync, scan: RepositoryScan): OverviewData {
  const targetDate = dateOf(scan.sync?.target_date) ?? dateOf(scan.selection?.date);
  const kline = object(scan.sync?.kline);
  const mktcap = object(scan.sync?.mktcap);
  const failedCodes = Array.isArray(scan.sync?.failed_codes_in_universe) ? scan.sync?.failed_codes_in_universe.length : 0;
  const noTrade = Array.isArray(kline.verified_no_trade) ? kline.verified_no_trade.length : 0;
  const universe = number(kline.universe_codes, number(mktcap.universe_codes));
  const covered = number(kline.target_date_covered);
  const dataState: HealthState = scan.sync?.ok === true && universe > 0 && covered + noTrade >= universe && failedCodes === 0 && number(kline.unexplained_stale_or_missing_codes && Array.isArray(kline.unexplained_stale_or_missing_codes) ? (kline.unexplained_stale_or_missing_codes as unknown[]).length : 0) === 0 ? 'passed' : scan.sync ? 'warning' : 'unknown';
  const strategies = object(scan.selection?.strategies);
  const strategyValues = Object.values(strategies).map(object);
  const candidates = strategyValues.reduce((sum, item) => sum + number(item.picks_count), 0);
  const market = findMarket(strategies, dateOf(scan.selection?.date));
  const blocked = scan.daily.selection.strategies.reduce((n,s) => n + s.filteredCount, 0);
  const selectionState: HealthState = !scan.selection ? 'unknown' : candidates > 0 ? 'passed' : market.allowed === false ? 'blocked' : 'warning';
  const decisionDate = dateOf(scan.decision?.decision_date);
  const decisionState: HealthState = !scan.decision ? 'unknown' : decisionDate !== targetDate ? 'stale' : 'passed';
  const positionState = object(scan.portfolio);
  const portfolioDate = dateOf(positionState.as_of_date);
  const portfolioState: HealthState = !scan.portfolio ? 'unknown' : portfolioDate !== targetDate ? 'stale' : 'passed';
  const actions = countActions(scan.decision);
  const research = makeResearch(scan.research, targetDate);
  syncLedger(database, scan, targetDate, dataState, selectionState, decisionState, portfolioState);
  const workspaceWarnings = [...(scan.workspace.changedFiles ? ['工作区存在未提交变更'] : []), ...(scan.workspace.temporaryFiles ? [`发现 ${scan.workspace.temporaryFiles} 个临时文件`] : [])];
  return {
    targetDate,
    daily: buildDaily(scan),
    dataGate: { state: dataState, label: stateLabel(dataState), detail: `${covered}/${universe || '?'} 只股票覆盖目标日，失败 ${failedCodes}，核验无成交 ${noTrade}`, asOf: dateOf(scan.sync?.target_date), sourcePath: scan.syncPath, universe, covered, noTrade, failed: failedCodes },
    selection: { state: selectionState, label: stateLabel(selectionState), detail: scan.selection ? `${Object.keys(strategies).length} 个策略，${candidates} 个候选${blocked ? `，红层阻断 ${blocked} 个过滤结果` : ''}` : '尚未找到选股运行', asOf: dateOf(scan.selection?.date), sourcePath: scan.selectionPath, strategies: Object.keys(strategies).length, candidates, blocked, noSignal: strategyValues.filter((item) => number(item.picks_count) === 0).length },
    decision: { state: decisionState, label: stateLabel(decisionState), detail: scan.decision ? `${text(scan.decision.plan_for, '未声明计划日')}，${Object.entries(actions).map(([key, value]) => `${key} ${value}`).join(' · ') || '无动作统计'}` : '未找到决策包', asOf: decisionDate, sourcePath: scan.decisionPath, planFor: text(scan.decision?.plan_for, null as unknown as string), actions, stateInputDate: dateOf(scan.decision?.state_input_date) },
    portfolio: { state: portfolioState, label: stateLabel(portfolioState), detail: scan.portfolio ? `${number((positionState.positions as unknown[] | undefined)?.length)} 个模型仓位，${text(positionState.pricing_basis, '未声明定价口径')}` : '未找到模型组合快照', asOf: portfolioDate, sourcePath: scan.portfolioPath, asOfDate: portfolioDate, positions: Array.isArray(positionState.positions) ? positionState.positions.length : 0, equity: typeof positionState.total_equity === 'number' ? positionState.total_equity : null, pricingBasis: text(positionState.pricing_basis, null as unknown as string) },
    market,
    timeline: [
      { id: 'data', label: '数据验收', state: dataState, detail: `${covered}/${universe || '?'} 覆盖` },
      { id: 'selection', label: '选股运行', state: selectionState, detail: `${candidates} 个候选` },
      { id: 'market', label: '红层状态', state: market.allowed === false ? 'blocked' : market.allowed ? 'passed' : 'unknown', detail: market.allowed === false ? '阻断新开仓' : market.allowed ? '允许新开仓' : '待核' },
      { id: 'decision', label: '收盘决策', state: decisionState, detail: decisionDate ? `决策日 ${decisionDate}` : '未运行' },
      { id: 'portfolio', label: '模型组合', state: portfolioState, detail: portfolioDate ? `状态日 ${portfolioDate}` : '未读取' },
    ],
    research, workspace: { ...scan.workspace, warnings: workspaceWarnings }, lastScannedAt: new Date().toISOString(),
  };
}

export function buildDataHealth(scan: RepositoryScan): DataHealthResponse {
  const sync = scan.sync ?? {};
  const kline = object(sync.kline); const mktcap = object(sync.mktcap); const active = object(sync.active_market_value); const indices = object(sync.indices);
  const target = dateOf(sync.target_date);
  const failed = Array.isArray(sync.failed_codes_in_universe) ? sync.failed_codes_in_universe.length : 0;
  const covered = number(kline.target_date_covered); const universe = number(kline.universe_codes, number(mktcap.universe_codes));
  const coverage = universe ? `${covered}/${universe} (${Math.round(covered / universe * 100)}%)` : '未读取';
  const indexDates = Object.values(indices).map(dateOf).filter((value): value is string => value !== null);
  return {
    checkedAt: new Date().toISOString(), evidencePath: scan.syncPath,
    datasets: [
      { id: 'mktcap', label: '市值快照 / 股票池', source: text(mktcap.source, '未知'), firstDate: target, lastDate: dateOf(mktcap.date), coverage: `${number(mktcap.universe_codes)} 只股票`, state: scan.sync ? 'passed' : 'unknown', detail: scan.sync ? '快照作为当日可复现股票池' : '没有同步验收证据' },
      { id: 'kline', label: '个股日线', source: '本地缓存 + provenance', firstDate: dateOf(kline.first_date), lastDate: dateOf(kline.last_date) ?? (covered > 0 ? target : null), coverage: universe ? `${covered}/${universe} (${(covered / universe * 100).toFixed(1)}%)` : coverage, state: !scan.sync ? 'unknown' : universe > 0 && covered === universe && failed === 0 ? 'passed' : 'warning', detail: `无成交核验 ${Array.isArray(kline.verified_no_trade) ? kline.verified_no_trade.length : 0} 只；无法解释缺口 ${Array.isArray(kline.unexplained_stale_or_missing_codes) ? kline.unexplained_stale_or_missing_codes.length : 0} 只` },
      { id: 'indices', label: '常用指数', source: '本地缓存', firstDate: null, lastDate: indexDates.sort().at(-1) ?? null, coverage: `${Object.keys(indices).length} 个指数`, state: indexDates.length === 7 && indexDates.every((value) => value === target) ? 'passed' : 'warning', detail: indexDates.length === 7 ? '7 个指数均有目标日' : '指数覆盖不完整' },
      { id: 'active-market-value', label: '0AMV / 红层输入', source: '本地缓存', firstDate: null, lastDate: dateOf(active.latest_available_date), coverage: `${number(active.rows)} 行`, state: dateOf(active.latest_available_date) === target ? 'passed' : 'warning', detail: active.latest_available_date ? `收盘 ${number(active.close).toFixed(2)}，变动 ${(number(active.change_pct) * 100).toFixed(2)}%` : '没有目标日 0AMV' },
    ],
    qualityChecks: [
      ...(scan.inputs ?? []),
      { label: '输入缺口', state: !scan.sync ? 'unknown' : sync.ok === true && universe > 0 && covered + (Array.isArray(kline.verified_no_trade) ? kline.verified_no_trade.length : 0) >= universe && !failed ? 'passed' : 'blocked',
        detail: [sync.failed_codes_in_universe, kline.unexplained_stale_or_missing_codes].flat().filter(Boolean).join('、') || (scan.sync ? coverage : '缺少同日验收') },
      { label: '目标日交易状态', state: sync.trading_day === true ? 'passed' : 'warning', detail: sync.trading_day === true ? `${target ?? '未知'} 是交易日` : '未确认交易日' },
      { label: '股票池失败代码', state: failed === 0 ? 'passed' : 'blocked', detail: `未处理失败 ${failed} 只` },
      { label: '选股可运行门', state: sync.selection && object(sync.selection).skipped === false ? 'passed' : sync ? 'warning' : 'unknown', detail: sync.selection ? text(object(sync.selection).reason, '验收证据允许进入选股') : '未找到选股门状态' },
    ],
  };
}

export function buildBacktestLab(scan: RepositoryScan, targetDate: string | null): BacktestLabResponse {
  const reports = scan.backtests.reports.map((item) => normalizeBacktest(item, targetDate));
  const experiments = scan.backtests.experiments.map((item) => normalizeBacktest(item, targetDate));
  const dashboards = scan.backtests.dashboards.map(normalizeDashboard);
  return { checkedAt: new Date().toISOString(), reportCount: reports.length, strategyCount: new Set(reports.map((item) => item.strategy).filter(Boolean)).size, reports, experiments, dashboardCount: dashboards.length, dashboards, usefulness: buildUsefulness(scan.backtests.windows, dashboards), windows: scan.backtests.windows };
}

function buildUsefulness(windows: RepositoryScan['backtests']['windows'], dashboards: ReturnType<typeof normalizeDashboard>[]) {
  const grouped = new Map<string, RepositoryScan['backtests']['windows']>();
  for (const row of windows) if (row.strategy) grouped.set(row.strategy, [...(grouped.get(row.strategy) ?? []), row]);
  return [...grouped.entries()].map(([strategy, rows]) => {
    const returns = rows.map((row) => row.totalReturn).filter((value): value is number => value !== null);
    const sharpes = rows.map((row) => row.sharpe).filter((value): value is number => value !== null);
    const drawdowns = rows.map((row) => row.maxDrawdown).filter((value): value is number => value !== null);
    const positiveWindows = returns.filter((value) => value > 0).length;
    const totalTrades = rows.reduce((sum, row) => sum + (row.trades ?? 0), 0);
    const evidenceWindows = rows.length;
    const averageReturn = mean(returns); const averageSharpe = mean(sharpes);
    const worstWindowReturn = returns.length ? Math.min(...returns) : null; const maxDrawdown = drawdowns.length ? Math.max(...drawdowns) : null;
    const recommendation: StrategyRecommendation = totalTrades === 0 ? '无有效信号' : averageReturn !== null && positiveWindows / evidenceWindows >= .8 && maxDrawdown !== null && maxDrawdown <= .1 ? '优先继续' : averageReturn !== null && averageReturn > 0 && positiveWindows > evidenceWindows / 2 ? '继续观察' : '暂不推荐';
    return { strategy, recommendation, conclusion: usefulnessConclusion(recommendation, evidenceWindows, positiveWindows, averageReturn, worstWindowReturn, maxDrawdown), evidenceWindows, positiveWindows, positiveRate: evidenceWindows ? positiveWindows / evidenceWindows : 0, averageReturn, averageSharpe, worstWindowReturn, maxDrawdown, totalTrades, dashboardUrl: dashboards.find((item) => item.strategy === strategy)?.htmlUrl ?? null };
  }).sort((left, right) => recommendationOrder(left.recommendation) - recommendationOrder(right.recommendation) || (right.averageReturn ?? -Infinity) - (left.averageReturn ?? -Infinity));
}
function mean(values: number[]) { return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null; }
function recommendationOrder(value: string) { return ({ '优先继续': 0, '继续观察': 1, '暂不推荐': 2, '无有效信号': 3 } as Record<string, number>)[value] ?? 4; }
function usefulnessConclusion(recommendation: string, windows: number, positive: number, average: number | null, worst: number | null, drawdown: number | null) {
  if (recommendation === '无有效信号') return `${windows} 个统一窗口均无成交，暂时不能判断策略是否有用。`;
  const base = `${positive}/${windows} 个窗口盈利，平均收益 ${percentText(average)}，最差窗口 ${percentText(worst)}，最大回撤 ${percentText(drawdown)}。`;
  return recommendation === '优先继续' ? `风险和收益证据相对均衡。${base}` : recommendation === '继续观察' ? `有正收益证据，但仍有明显弱窗口。${base}` : `当前统一窗口证据不足以支持继续投入。${base}`;
}
function percentText(value: number | null) { return value === null ? '未知' : `${(value * 100).toFixed(2)}%`; }

function normalizeBacktest(item: BacktestScan, targetDate: string | null) {
  const metrics = item.metrics;
  const artifactDate = item.lastModified?.slice(0, 10) ?? null;
  const htmlName = item.htmlPath?.split(/[\\/]/).pop();
  return {
    id: item.id, kind: item.kind, strategy: item.strategy, label: item.label,
    periodStart: item.periodStart, periodEnd: item.periodEnd, generatedAt: item.generatedAt,
    artifactDate, state: artifactDate && targetDate && artifactDate < targetDate ? 'stale' as const : 'passed' as const,
    totalReturn: numeric(metrics.total_return), annualizedReturn: numeric(metrics.annualized_return), maxDrawdown: numeric(metrics.max_drawdown), sharpe: numeric(metrics.sharpe_ratio), trades: integer(metrics.total_trades), winRate: numeric(metrics.win_rate), profitFactor: numeric(metrics.profit_factor),
    ledger: item.ledger, jsonPath: item.jsonPath, htmlUrl: htmlName ? `/api/backtests/report/${encodeURIComponent(htmlName)}` : null, directoryPath: item.directoryPath, summary: item.summary,
  };
}
function normalizeDashboard(item: RepositoryScan['backtests']['dashboards'][number]) {
  const artifactDate = item.lastModified?.slice(0, 10) ?? null;
  return {
    id: item.id, kind: item.kind, label: item.label, folder: item.folder, fileName: item.fileName,
    relativePath: item.relativePath, strategy: item.strategy, periodStart: item.periodStart, periodEnd: item.periodEnd,
    artifactDate, size: item.size, htmlUrl: `/api/backtests/report?path=${encodeURIComponent(item.relativePath)}`,
    relatedReportUrl: item.relatedReportPath ? `/api/backtests/report?path=${encodeURIComponent(item.relativePath.replace(/_trade_dashboard\.html$/, '.html'))}` : null,
    sourceJsonPath: item.sourceJsonPath,
  };
}
function numeric(value: unknown) { return typeof value === 'number' && Number.isFinite(value) ? value : null; }
function integer(value: unknown) { return typeof value === 'number' && Number.isFinite(value) ? Math.trunc(value) : null; }

function stateLabel(state: HealthState) { return ({ passed: '通过', warning: '注意', stale: '过期', blocked: '阻断', unknown: '未知' } as const)[state]; }
function findMarket(strategies: JsonObject, targetDate: string | null): OverviewData['market'] {
  for (const item of Object.values(strategies).map(object)) {
    const gate = object(object(item.metadata).red_layer_gate);
    if (!Object.keys(gate).length) continue;
    const last = object(object(gate.last_decisions)[targetDate ?? '']);
    const current = targetDate && dateOf(gate.latest_date) === targetDate;
    return {
      regime: text(last.regime) || (current ? text(gate.latest_regime) : '') || null,
      allowed: typeof last.allowed === 'boolean' ? last.allowed : null,
      source: text(last.source) || text(gate.source) || null,
      sourceDate: dateOf(last.source_date) ?? (current ? targetDate : null),
      reason: text(last.reason) || null,
    };
  }
  return { regime: null, allowed: null, source: null, reason: null };
}
function countActions(decision: JsonObject | null) { const result: Record<string, number> = {}; for (const item of Array.isArray(decision?.actions) ? decision.actions : []) { const action = text(object(item).action, 'unknown'); result[action] = (result[action] ?? 0) + 1; } return result; }
function makeResearch(research: RepositoryScan['research'], target: string | null): ResearchCard[] {
  const defs = { rq1: ['RQ1 行业轮动', '上证 MA 上行区间内的申万一级行业相对强弱峰值顺序'], rq2: ['RQ2 涨价财报印证', '涨价公告后的财报印证与事件收益'], rq3: ['RQ3 财报量价齐升', '财报改善和股价拉伸的中长期相对收益'] } as const;
  return (Object.keys(defs) as Array<keyof typeof defs>).map((id) => { const item = research[id]; const [title, question] = defs[id]; const state: HealthState = !item.artifactPath ? 'unknown' : target && item.artifactDate && item.artifactDate < target ? 'stale' : 'passed'; const limitations = id === 'rq3' ? ['仅允许引用 clean_*.csv', '研究产物早于当前行情扫描'] : id === 'rq2' ? ['需要检查披露可见性、公告 gap 与严格 OOS'] : ['描述性研究，不自动晋级生产策略']; return { id, title, question, state, artifactDate: item.artifactDate, dataAsOf: item.dataAsOf, evidence: item.artifactPath ? '已有可读产物' : '未发现可读产物', limitations, artifactPath: item.artifactPath }; });
}
function syncLedger(database: DatabaseSync, scan: RepositoryScan, target: string | null, ...states: HealthState[]) {
  const now = new Date().toISOString();
  const entries = [
    ['sync', scan.syncPath, dateOf(scan.sync?.target_date), states[0]],
    ['selection', scan.selectionPath, dateOf(scan.selection?.date), states[1]],
    ['daily-selection-detail', scan.daily.selection.resultPath, scan.daily.selection.date, scan.daily.selection.resultPath ? states[1] : 'unknown'],
    ['daily-research', scan.daily.research.path, scan.daily.research.date, scan.daily.research.path ? 'passed' : 'unknown'],
    ['decision', scan.decisionPath, dateOf(scan.decision?.decision_date), states[2]],
    ['portfolio', scan.portfolioPath, dateOf(scan.portfolio?.as_of_date), states[3]],
  ] as const;
  const run = database.prepare('INSERT INTO cockpit_runs(id,kind,run_date,status,source_path,metadata_json,updated_at) VALUES (lower(hex(randomblob(16))),?,?,?,?,?,?) ON CONFLICT(kind,source_path) DO UPDATE SET run_date=excluded.run_date,status=excluded.status,metadata_json=excluded.metadata_json,updated_at=excluded.updated_at');
  const artifact = database.prepare('INSERT INTO cockpit_artifacts(path,artifact_type,entity_date,readable,updated_at,metadata_json) VALUES (?,?,?,?,?,?) ON CONFLICT(path) DO UPDATE SET entity_date=excluded.entity_date,readable=excluded.readable,updated_at=excluded.updated_at,metadata_json=excluded.metadata_json');
  for (const [kind, path, runDate, state] of entries) if (path) { run.run(kind, runDate ?? target, state, path, '{}', now); artifact.run(path, kind, runDate ?? target, 1, now, '{}'); }
}
