import type { PaperAccount } from './evidence';

export type HomeSyncState = 'completed' | 'syncing' | 'failed' | 'stalled' | 'not-started' | 'holiday' | 'unknown';
export type HoldingsState = 'not-connected' | 'missing-ledger' | 'empty' | 'pending-quote' | 'live';

export interface ActiveMarketValue {
  state: 'valid' | 'missing';
  value: number | null;
  dataAsOf: string | null;
  source: string | null;
  previous?: { date: string; close: number } | null;
  regime?: 'bull' | 'bear' | null;
}

export interface HomeHolding {
  code: string;
  shares: number;
  cost: number | null;
  action: '止损' | '卖出' | '卖一半' | '保留' | null;
  quote: number | null;
  quoteAt: string | null;
  quoteState: 'live' | 'stale' | 'missing';
  reason: string;
}

export interface HomeHoldings {
  state: HoldingsState;
  source: string | null;
  asOf: string | null;
  issue: string | null;
  items: HomeHolding[];
}

export interface HomeSync {
  state: HomeSyncState;
  label: string;
  detail: string;
  displayDate: string | null;
  latestCompletedDate: string | null;
  selectionDate: string | null;
  candidates: number | null;
  foldedByDefault: boolean;
  tradingDay: boolean | null;
}

export interface HomeData {
  now: string;
  activeMarketValue: ActiveMarketValue;
  holdings: HomeHoldings;
  sync: HomeSync;
  account: PaperAccount | null;
}

export function isHomeData(value: unknown): value is HomeData {
  if (!value || typeof value !== 'object') return false;
  const item = value as Partial<HomeData>;
  return typeof item.now === 'string' && !!item.activeMarketValue && !!item.holdings && !!item.sync;
}
