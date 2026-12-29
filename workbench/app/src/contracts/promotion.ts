export interface Execution {
  code: string; action: string; requested: number; filled: number; fee: number;
  price: number | null; delta: number; reason: string;
}
export interface LedgerDay {
  date: string; plan: string; equity: number; cash: number; executions: Execution[];
}
export interface Trail {
  days: LedgerDay[]; issue: string | null; strategy: string | null;
}
export interface Review {
  decision: string; owner: string; at: string; reason: string; previous: string | null;
}
export interface Promotion {
  strategy: string; version: string; params: string; source: string; digest: string;
  account: string | null; stage: string; issues: string[]; history: Review[];
  configured: string; registered: boolean; match: boolean; status: string;
  hypothesis: string; rules: string; snapshot: string; run: string; report: string;
  windows: { start: string; end: string; oos: boolean; trades: number; gain: number; drawdown: number }[];
}
