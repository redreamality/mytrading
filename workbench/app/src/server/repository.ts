import { closedTrades, inputChecks } from './input-checks.ts';
import { execFileSync } from 'node:child_process';
import { access, readdir, readFile, stat } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { scanBacktestDashboards, type BacktestDashboardScan } from './backtest-dashboard';
import { scanDaily, type DailyScan } from './daily';

type JsonObject = Record<string, unknown>;
const dateOf = (value: unknown) => typeof value === 'string' && /^\d{4}-?\d{2}-?\d{2}$/.test(value) ? value.replace(/^(\d{4})(\d{2})(\d{2})$/, '$1-$2-$3') : null;
export interface RepositoryScan {
  inputs?: Awaited<ReturnType<typeof inputChecks>>;
  root: string;
  sync: JsonObject | null;
  syncPath: string | null;
  selection: JsonObject | null;
  selectionPath: string | null;
  decision: JsonObject | null;
  decisionPath: string | null;
  portfolio: JsonObject | null;
  portfolioPath: string | null;
  activeMarketValue: { value: number | null; dataAsOf: string | null; source: string | null; state: 'valid' | 'missing' };
  research: { rq1: ResearchScan; rq2: ResearchScan; rq3: ResearchScan };
  daily: DailyScan;
  backtests: { reports: BacktestScan[]; experiments: BacktestScan[]; windows: BacktestWindow[]; dashboards: BacktestDashboardScan[] };
  workspace: { changedFiles: number; temporaryFiles: number; latestArtifacts: Array<{ path: string; type: string; date: string | null }> };
}
export interface ResearchScan { artifactPath: string | null; artifactDate: string | null; dataAsOf: string | null; metadata: JsonObject | null }
export interface BacktestScan {
  ledger?: ReturnType<typeof closedTrades>;
  id: string; kind: 'report' | 'experiment'; strategy: string | null; label: string;
  periodStart: string | null; periodEnd: string | null; generatedAt: string | null;
  metrics: JsonObject; jsonPath: string | null; htmlPath: string | null;
  directoryPath: string | null; summary: JsonObject | null; lastModified: string | null;
}
export interface BacktestWindow {
  strategy: string; window: string; start: string; end: string;
  totalReturn: number | null; annualizedReturn: number | null; maxDrawdown: number | null;
  sharpe: number | null; trades: number | null; winRate: number | null;
  profitFactor: number | null; jsonPath: string | null;
}
export async function scanRepository(start = process.cwd()): Promise<RepositoryScan> {
  const root = await findRoot(start);
  const sync = await newestJson(join(root, 'artifacts', 'automation', 'sync'), 'final_data_verification.json');
  const selection = await newestJson(join(root, 'artifacts', 'selection'), 'summary.json');
  const decision = await newestJson(join(root, 'artifacts', 'decision'), 'decision.json');
  const portfolioPath = join(root, 'artifacts', 'portfolio', 'model_state_latest.json');
  const portfolio = await readJson(portfolioPath);
  const activeMarketValue = await scanActiveMarketValue(root);
  return {
    root, inputs: await inputChecks(root, [dateOf(selection?.value.date), dateOf(sync?.value.target_date)].filter(Boolean).sort().at(-1) ?? null), sync: sync?.value ?? null, syncPath: sync?.path ?? null,
    selection: selection?.value ?? null, selectionPath: selection?.path ?? null,
    decision: decision?.value ?? null, decisionPath: decision?.path ?? null,
    portfolio: portfolio ? portfolio.value : null, portfolioPath: portfolio ? portfolioPath : null,
    activeMarketValue,
    research: {
      rq1: await scanResearch(root, 'rq1', false),
      rq2: await scanResearch(root, 'rq2', true),
      rq3: await scanResearch(root, 'rq3', true),
    },
    daily: await scanDaily(root, dateOf(selection?.value.date) ?? dateOf(sync?.value.target_date)),
    backtests: await scanBacktests(root),
    workspace: await scanWorkspace(root),
  };
}

async function scanActiveMarketValue(root: string): Promise<RepositoryScan['activeMarketValue']> {
  const dataRoot = process.env.MYTRADING_DATA_ROOT || root;
  const path = join(dataRoot, 'data', 'active_market_value', '0amv_daily.csv');
  try {
    const lines = (await readFile(path, 'utf8')).replace(/^\uFEFF/, '').split(/\r?\n/).filter(line => line.trim());
    const header = splitCsv(lines.shift() ?? '').map(value => value.toLowerCase());
    const dateIndex = header.indexOf('date');
    const closeIndex = header.indexOf('close');
    for (const line of [...lines].reverse()) {
      const values = splitCsv(line);
      const date = dateOf(values[dateIndex]);
      const close = Number(values[closeIndex]);
      if (date && Number.isFinite(close)) return { value: close, dataAsOf: date, source: path, state: 'valid' };
    }
  } catch { /* external data root is optional in packaged previews */ }
  return { value: null, dataAsOf: null, source: path, state: 'missing' };
}

async function findRoot(start: string): Promise<string> {
  let current = resolve(start);
  for (;;) {
    if (existsSync(join(current, '.git')) || existsSync(join(current, 'pyproject.toml'))) return current;
    const parent = dirname(current);
    if (parent === current) return resolve(start, '..');
    current = parent;
  }
}

async function newestJson(parent: string, fileName: string): Promise<{ path: string; value: JsonObject } | null> {
  const dirs = await datedDirectories(parent);
  for (const dir of dirs) {
    const candidate = join(parent, dir, fileName);
    const result = await readJson(candidate);
    if (result) return { path: candidate, value: result.value };
  }
  return null;
}

async function datedDirectories(parent: string): Promise<string[]> {
  try {
    const entries = await readdir(parent, { withFileTypes: true });
    return entries.filter((entry) => entry.isDirectory() && /^\d{4}-?\d{2}-?\d{2}$/.test(entry.name)).map((entry) => entry.name).sort().reverse();
  } catch { return []; }
}

async function readJson(path: string): Promise<{ path: string; value: JsonObject } | null> {
  try {
    const value: unknown = JSON.parse(await readFile(path, 'utf8'));
    return value !== null && typeof value === 'object' && !Array.isArray(value) ? { path, value: value as JsonObject } : null;
  } catch { return null; }
}

async function scanResearch(root: string, id: 'rq1' | 'rq2' | 'rq3', dated: boolean): Promise<ResearchScan> {
  const parent = join(root, 'research', id, 'output');
  const directory = dated ? (await datedDirectories(parent))[0] : null;
  const base = directory ? join(parent, directory) : parent;
  const files = await safeFiles(base);
  const artifact = files.find((name) => id === 'rq3' ? /^clean_.*\.csv$/.test(name) : /report\.html$|strict_walkforward.*\.(json|csv|md)$|walkforward.*\.(json|csv|md)$/.test(name));
  const metadataPath = id === 'rq1' ? join(base, 'run_metadata.json') : join(base, 'run_metadata.json');
  const metadata = await readJson(metadataPath);
  const artifactPath = artifact ? join(base, artifact) : null;
  let artifactDate = directory ?? null;
  if (artifactPath) { try { artifactDate = (await stat(artifactPath)).mtime.toISOString().slice(0, 10); } catch { /* optional metadata */ } }
  const dataAsOf = typeof metadata?.value.end_date === 'string' ? metadata.value.end_date : directory;
  return { artifactPath, artifactDate, dataAsOf, metadata: metadata?.value ?? null };
}

async function safeFiles(path: string): Promise<string[]> {
  try { return (await readdir(path, { withFileTypes: true })).filter((entry) => entry.isFile()).map((entry) => entry.name); } catch { return []; }
}

async function scanBacktests(root: string): Promise<RepositoryScan['backtests']> {
  const base = join(root, 'artifacts', 'backtest');
  const reports: BacktestScan[] = [];
  for (const name of await safeFiles(base)) {
    const match = /^(?<strategy>.+)_(?<start>\d{4}-\d{2}-\d{2})_(?<end>\d{4}-\d{2}-\d{2})\.json$/.exec(name);
    if (!match?.groups) continue;
    const parsed = await readJson(join(base, name));
    if (!parsed) continue;
    const htmlPath = join(base, name.replace(/\.json$/, '.html'));
    reports.push({ ledger: closedTrades(parsed.value), id: `report:${name}`, kind: 'report', strategy: match.groups.strategy, label: match.groups.strategy, periodStart: match.groups.start, periodEnd: match.groups.end, generatedAt: textValue(parsed.value.generated_at), metrics: objectValue(parsed.value.metrics), jsonPath: parsed.path, htmlPath: await exists(htmlPath) ? htmlPath : null, directoryPath: null, summary: null, lastModified: await modifiedDate(parsed.path) });
  }
  const experiments: BacktestScan[] = [];
  try {
    const entries = await readdir(base, { withFileTypes: true });
    for (const entry of entries.filter((item) => item.isDirectory())) {
      const summary = await readJson(join(base, entry.name, 'summary.json'));
      if (!summary) continue;
      experiments.push({ id: `experiment:${entry.name}`, kind: 'experiment', strategy: null, label: entry.name, periodStart: null, periodEnd: null, generatedAt: textValue(summary.value.generated_at), metrics: {}, jsonPath: null, htmlPath: null, directoryPath: join(base, entry.name), summary: summary.value, lastModified: await modifiedDate(summary.path) });
    }
  } catch { /* optional backtest tree */ }
  const dashboards = await scanBacktestDashboards(base);
  return { reports: reports.sort(compareBacktest).slice(0, 60), experiments: experiments.sort(compareBacktest).slice(0, 30), windows: await readWindowRows(base), dashboards };
}

async function readWindowRows(base: string): Promise<BacktestWindow[]> {
  try {
    const lines = (await readFile(join(base, 'strategy_window_backtest_table.csv'), 'utf8')).trim().split(/\r?\n/);
    const header = lines.shift()?.split(',') ?? [];
    return lines.slice(0, 60).map((line) => {
      const values = line.split(','); const item = Object.fromEntries(header.map((key, index) => [key, values[index] ?? '']));
      return { strategy: item.策略 || item.strategy, window: item.时间段 || item.window, start: item.开始 || item.start, end: item.结束 || item.end, totalReturn: percentNumber(item.总收益 || item.total_return), annualizedReturn: percentNumber(item.年化收益 || item.annualized_return), maxDrawdown: percentNumber(item.最大回撤 || item.max_drawdown), sharpe: plainNumber(item.夏普 || item.sharpe), trades: plainNumber(item.交易数 || item.total_trades), winRate: percentNumber(item.胜率 || item.win_rate), profitFactor: plainNumber(item.盈亏比 || item.profit_factor), jsonPath: item.JSON || item.json_path || null };
    });
  } catch { return []; }
}

function compareBacktest(left: BacktestScan, right: BacktestScan) { return (right.lastModified ?? '').localeCompare(left.lastModified ?? ''); }
function textValue(value: unknown) { return typeof value === 'string' ? value : null; }
function objectValue(value: unknown): JsonObject { return value !== null && typeof value === 'object' && !Array.isArray(value) ? value as JsonObject : {}; }
async function exists(path: string) { try { await access(path); return true; } catch { return false; } }
async function modifiedDate(path: string) { try { return (await stat(path)).mtime.toISOString(); } catch { return null; } }
function plainNumber(value: string | undefined) { const parsed = Number(value); return Number.isFinite(parsed) ? parsed : null; }
function percentNumber(value: string | undefined) { if (!value) return null; const normalized = value.endsWith('%') ? value.slice(0, -1) : value; const parsed = Number(normalized); return Number.isFinite(parsed) ? (value.endsWith('%') ? parsed / 100 : parsed) : null; }
function splitCsv(line: string) { const values: string[] = []; let value = ''; let quoted = false; for (let index = 0; index < line.length; index += 1) { const char = line[index]; if (char === '"' && line[index + 1] === '"') { value += '"'; index += 1; } else if (char === '"') quoted = !quoted; else if (char === ',' && !quoted) { values.push(value.trim()); value = ''; } else value += char; } values.push(value.trim()); return values; }

async function scanWorkspace(root: string) {
  let changedFiles = 0;
  try { changedFiles = execFileSync('git', ['status', '--short'], { cwd: root, encoding: 'utf8' }).split(/\r?\n/).filter(Boolean).length; } catch { /* git is optional in exported sources */ }
  let temporaryFiles = 0;
  try {
    const entries = await readdir(root, { withFileTypes: true });
    temporaryFiles = entries.filter((entry) => entry.name.startsWith('.tmp_') || entry.name.endsWith('.tmp')).length;
  } catch { /* root may be unavailable in a packaged preview */ }
  const latestArtifacts: Array<{ path: string; type: string; date: string | null }> = [];
  for (const item of await recentArtifacts(root)) latestArtifacts.push(item);
  return { changedFiles, temporaryFiles, latestArtifacts };
}

async function recentArtifacts(root: string) {
  const candidates = [
    ['sync', join(root, 'artifacts', 'automation', 'sync')],
    ['selection', join(root, 'artifacts', 'selection')],
    ['decision', join(root, 'artifacts', 'decision')],
    ['research', join(root, 'research')],
  ] as const;
  const result: Array<{ path: string; type: string; date: string | null }> = [];
  for (const [type, path] of candidates) {
    try { await access(path); result.push({ path, type, date: null }); } catch { /* missing optional tree */ }
  }
  return result;
}
