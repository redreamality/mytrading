import type { AutomationRun, EvidenceBatch, PaperAccount, ResearchDocument } from './evidence';

export type HealthState = 'passed' | 'warning' | 'stale' | 'blocked' | 'unknown';

export interface StatusMetric {
  state: HealthState;
  label: string;
  detail: string;
  asOf: string | null;
  sourcePath: string | null;
}

export interface OverviewData {
  targetDate: string | null;
  daily: DailyData;
  dataGate: StatusMetric & { universe: number; covered: number; noTrade: number; failed: number };
  selection: StatusMetric & { strategies: number; candidates: number; blocked: number; noSignal: number };
  decision: StatusMetric & { planFor: string | null; actions: Record<string, number>; stateInputDate: string | null };
  portfolio: StatusMetric & { asOfDate: string | null; positions: number; equity: number | null; pricingBasis: string | null };
  market: { regime: string | null; allowed: boolean | null; source: string | null; sourceDate?: string | null; reason: string | null };
  timeline: Array<{ id: string; label: string; state: HealthState; detail: string }>;
  research: ResearchCard[];
  workspace: WorkspaceHealth;
  lastScannedAt: string;
}

export interface DailyData {
  promotions: import('./promotion').Promotion[];
  targetDate: string | null;
  run: AutomationRun;
  accounts: PaperAccount[];
  documents: ResearchDocument[];
  evidence: EvidenceBatch;
  state: HealthState;
  selection: {
    state: HealthState;
    date: string | null;
    totalStocks: number;
    candidates: number;
    strategies: Array<{
      id: string; candidates: number; elapsedSeconds: number | null;
      state: 'succeeded' | 'no_signal' | 'blocked' | 'failed'; filteredCount: number;
      gateReason: string | null; path: string | null;
    }>;
    picks: Array<{ name: string; code: string; selector: string; stopPrice: number | null; rewardRisk: number | null; marketCap: number | null }>;
    summaryPath: string | null;
    resultPath: string | null;
  };
  research: {
    state: HealthState; date: string | null; path: string | null; title: string | null;
    conclusions: Array<{ heading: string; text: string }>;
    uncertainties: string[];
  };
  schedule: { label: string; cadence: string; sourcePath: string; steps: Array<{ id: string; label: string }> };
}

export interface ResearchCard {
  id: 'rq1' | 'rq2' | 'rq3';
  title: string;
  question: string;
  state: HealthState;
  artifactDate: string | null;
  dataAsOf: string | null;
  evidence: string;
  limitations: string[];
  artifactPath: string | null;
}

export interface WorkspaceHealth {
  changedFiles: number;
  temporaryFiles: number;
  latestArtifacts: Array<{ path: string; type: string; date: string | null }>;
  warnings: string[];
}

export interface DataHealthResponse {
  checkedAt: string;
  evidencePath: string | null;
  datasets: Array<{
    id: string;
    label: string;
    source: string;
    firstDate: string | null;
    lastDate: string | null;
    coverage: string;
    state: HealthState;
    detail: string;
  }>;
  qualityChecks: Array<{ label: string; state: HealthState; detail: string }>;
}

export interface BacktestReport {
  ledger?: { date: string | null; equity: number | null; total: number; trades: Array<{
    code: string | null; shares: number | null; entry: number | null; exit: number | null;
    buy: string | null; sell: string | null; fee: number | null }> };
  id: string; kind: 'report' | 'experiment'; strategy: string | null; label: string;
  periodStart: string | null; periodEnd: string | null; generatedAt: string | null;
  artifactDate: string | null; state: HealthState; totalReturn: number | null;
  annualizedReturn: number | null; maxDrawdown: number | null; sharpe: number | null;
  trades: number | null; winRate: number | null; profitFactor: number | null;
  jsonPath: string | null; htmlUrl: string | null; directoryPath: string | null;
  summary: Record<string, unknown> | null;
}

export interface BacktestLabResponse {
  checkedAt: string;
  reportCount: number;
  strategyCount: number;
  reports: BacktestReport[];
  experiments: BacktestReport[];
  dashboardCount: number;
  dashboards: Array<{
    id: string; kind: 'trade-dashboard' | 'dashboard' | 'index'; label: string; folder: string; fileName: string;
    relativePath: string; strategy: string | null; periodStart: string | null; periodEnd: string | null;
    artifactDate: string | null; size: number; htmlUrl: string; relatedReportUrl: string | null; sourceJsonPath: string | null;
  }>;
  usefulness: Array<{
    strategy: string;
    recommendation: '优先继续' | '继续观察' | '暂不推荐' | '无有效信号';
    conclusion: string;
    evidenceWindows: number;
    positiveWindows: number;
    positiveRate: number;
    averageReturn: number | null;
    averageSharpe: number | null;
    worstWindowReturn: number | null;
    maxDrawdown: number | null;
    totalTrades: number;
    dashboardUrl: string | null;
  }>;
  windows: Array<{ strategy: string; window: string; start: string; end: string; totalReturn: number | null; annualizedReturn: number | null; maxDrawdown: number | null; sharpe: number | null; trades: number | null; winRate: number | null; profitFactor: number | null; jsonPath: string | null }>;
}

export function isOverviewData(value: unknown): value is OverviewData {
  return value !== null && typeof value === 'object' && 'targetDate' in value && 'daily' in value && isDailyData(value.daily) && 'dataGate' in value && 'timeline' in value && 'research' in value;
}

export function isDailyData(value: unknown): value is DailyData {
  if (value === null || typeof value !== 'object') return false;
  const data = value as Partial<DailyData>;
  return !!data.selection && !!data.research && Array.isArray(data.run?.stages) && Array.isArray(data.accounts)
    && Array.isArray(data.promotions) && Array.isArray(data.documents) && Array.isArray(data.evidence?.signals);
}

export function isDataHealthResponse(value: unknown): value is DataHealthResponse {
  return value !== null && typeof value === 'object' && 'datasets' in value && 'qualityChecks' in value;
}

export function isBacktestLabResponse(value: unknown): value is BacktestLabResponse {
  if (value === null || typeof value !== 'object') return false;
  const candidate = value as Record<string, unknown>;
  return typeof candidate.checkedAt === 'string'
    && typeof candidate.reportCount === 'number'
    && Number.isInteger(candidate.reportCount)
    && typeof candidate.strategyCount === 'number'
    && Number.isInteger(candidate.strategyCount)
    && Array.isArray(candidate.reports)
    && Array.isArray(candidate.experiments)
    && typeof candidate.dashboardCount === 'number'
    && Number.isInteger(candidate.dashboardCount)
    && Array.isArray(candidate.dashboards)
    && Array.isArray(candidate.usefulness)
    && Array.isArray(candidate.windows);
}
