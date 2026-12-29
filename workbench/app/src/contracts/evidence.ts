export interface AutomationRun {
  date: string | null;
  status: string | null;
  stages: { id: string; status: string; seconds: number | null }[];
  source: string | null;
  report: string | null;
  completion: { task: boolean | null; delivery: boolean | null; degraded: boolean | null } | null;
}

export interface SignalEvidence {
  code: string;
  strategy: string;
  confirmed: boolean | null;
  close: number | null;
  rationale: string[];
}

export interface EvidenceBatch {
  source: string | null;
  signals: SignalEvidence[];
  issue: string | null;
  researched: number | null;
  errors: Record<string, string>;
}

export interface PaperState {
  cash: number;
  equity: number | null;
  positions: { code: string; shares: number; strategy: string | null; cost: number | null }[];
}

export interface PaperAccount {
  trail?: import('./promotion').Trail;
  source: string;
  verification: boolean;
  date: string | null;
  issue: string | null;
  settled: PaperState | null;
  target: PaperState | null;
  planFor: string | null;
  actions: { code: string; action: string; shares: number | null; reasons: string[] }[] | null;
}

export interface ResearchDocument {
  title: string;
  date: string | null;
  path: string;
  excerpt: string;
}
