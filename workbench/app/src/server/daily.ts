import { access, readdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { AutomationRun, EvidenceBatch, PaperAccount, ResearchDocument } from '../contracts/evidence';
import { latestRun, readEvidence } from './automation.ts';
import { isoDay } from './artifact-reader.ts';
import { scanPromotions } from './promotion-scan.ts';
import { scanAccounts } from './paper-account.ts';
import { researchIndex } from './research-documents.ts';

type JsonObject = Record<string, unknown>;
export type DailyStrategyState = 'succeeded' | 'no_signal' | 'blocked' | 'failed';
export interface DailyPickScan { name: string; code: string; selector: string; stopPrice: number | null; rewardRisk: number | null; marketCap: number | null }
export interface DailyStrategyScan {
  id: string; candidates: number; elapsedSeconds: number | null; state: DailyStrategyState;
  filteredCount: number; gateReason: string | null; path: string | null;
}
export interface DailySelectionScan {
  date: string | null; totalStocks: number; summaryPath: string | null; resultPath: string | null;
  strategies: DailyStrategyScan[]; picks: DailyPickScan[];
}
export interface DailyConclusionScan { heading: string; text: string }
export interface DailyResearchScan {
  date: string | null; path: string | null; title: string | null;
  conclusions: DailyConclusionScan[]; uncertainties: string[];
}
export interface DailyScan {
  promotions: import('../contracts/promotion').Promotion[];
  targetDate: string | null; selection: DailySelectionScan; research: DailyResearchScan;
  run: AutomationRun; evidence: EvidenceBatch; accounts: PaperAccount[]; documents: ResearchDocument[];
}

export async function scanDaily(root: string, targetDate: string | null): Promise<DailyScan> {
  const date = isoDay(targetDate) ?? isoDay((await datedDirectories(join(root, 'artifacts', 'selection')))[0]);
  const compact = date?.replaceAll('-', '') ?? null;
  const selectionRoot = join(root, 'artifacts', 'selection');
  const selectionDir = await selectionDirectory(selectionRoot, date, compact);
  const summaryPath = selectionDir ? join(selectionDir, 'summary.json') : null;
  const summary = summaryPath ? await readJson(summaryPath) : null;
  const resultPath = compact ? join(selectionRoot, `selection_result_${compact}.csv`) : null;
  const dated = summary && isoDay(summary.date) === date ? summary : null;
  const [selection, research, run, evidence, accounts, documents] = await Promise.all([
    readSelection(date, selectionDir, dated, summaryPath, resultPath),
    readResearch(root, date, compact), latestRun(root), readEvidence(root, date),
    scanAccounts(root), researchIndex(root, date),
  ]);
  return { promotions: await scanPromotions(root, accounts), targetDate: run.date ?? date, selection, research, run, evidence, accounts, documents };
}

async function readSelection(date: string | null, directory: string | null, summary: JsonObject | null, summaryPath: string | null, resultPath: string | null): Promise<DailySelectionScan> {
  const strategies = object(summary?.strategies);
  const rows: DailyStrategyScan[] = [];
  for (const [id, raw] of Object.entries(strategies)) {
    const item = object(raw); const path = directory && /^[\w-]+$/.test(id) ? join(directory, `${id}.json`) : null;
    const content = path ? await readJson(path) : null;
    const result = content?.date && isoDay(content.date) !== date ? null : content;
    const metadata = object(item.metadata ?? result?.metadata);
    const gate = object(metadata.red_layer_gate); const decision = object(object(gate.last_decisions)[date ?? '']);
    const candidates = number(item.picks_count, Array.isArray(result?.picks) ? result?.picks.length : 0);
    const blocked = number(gate.filtered_count); const gateReason = text(decision.reason, null);
    const state: DailyStrategyState = !result && path ? 'failed' : decision.allowed === false ? 'blocked' : candidates > 0 ? 'succeeded' : 'no_signal';
    rows.push({ id, candidates, elapsedSeconds: numberOrNull(item.elapsed_seconds ?? result?.elapsed_seconds), state, filteredCount: blocked, gateReason, path: typeof result?.__path === 'string' ? result.__path : path });
  }
  return { date, totalStocks: number(summary?.total_stocks), summaryPath: summaryPath && summary ? summaryPath : null, resultPath: resultPath && await exists(resultPath) ? resultPath : null, strategies: rows, picks: await readPicks(resultPath) };
}

async function readPicks(path: string | null): Promise<DailyPickScan[]> {
  if (!path) return [];
  try {
    const lines = (await readFile(path, 'utf8')).replace(/^\uFEFF/, '').split(/\r?\n/).filter((line) => line.trim());
    const headers = splitCsv(lines.shift() ?? '');
    return lines.map((line) => {
      const values = splitCsv(line); const get = (...names: string[]) => names.map((name) => values[headers.indexOf(name)]).find((value) => value !== undefined) ?? '';
      return { name: get('股票名称', 'name'), code: get('股票代码', 'code', 'symbol'), selector: get('选择器', 'selector', 'strategy'), stopPrice: numberOrNull(get('计划止损价', 'stop_price')), rewardRisk: numberOrNull(get('盈亏比', 'reward_risk')), marketCap: numberOrNull(get('市值(亿元)', 'market_cap')) };
    }).filter((item) => item.code);
  } catch { return []; }
}

async function readResearch(root: string, date: string | null, compact: string | null): Promise<DailyResearchScan> {
  const path = compact ? join(root, 'docs', 'research', `selection-${compact}-full-company-research.md`) : null;
  if (!path) return { date, path: null, title: null, conclusions: [], uncertainties: [] };
  try {
    const lines = (await readFile(path, 'utf8')).split(/\r?\n/); const title = lines.find((line) => /^#\s+/.test(line))?.replace(/^#\s+/, '').trim() ?? null;
    const sections = lines.map((line, index) => ({ line, index })).filter(({ line }) => /^#{2,4}\s+/.test(line));
    const conclusions: DailyConclusionScan[] = []; const uncertainties: string[] = [];
    for (const section of sections) {
      const heading = section.line.replace(/^#{2,4}\s+/, '').trim();
      if (!/结论/.test(heading) && !/不确定性/.test(heading)) continue;
      const next = sections.find((item) => item.index > section.index)?.index ?? lines.length;
      const body = lines.slice(section.index + 1, next).filter((line) => line.trim() && !/^#{2,4}\s+/.test(line)).map(cleanMarkdownLine);
      if (/不确定性/.test(heading)) uncertainties.push(...body.filter(Boolean).slice(0, 8));
      else { const text = body.filter(Boolean).join(' ').trim(); if (text) conclusions.push({ heading, text: truncate(text, 600) }); }
    }
    return { date, path, title, conclusions: conclusions.slice(0, 12), uncertainties: uncertainties.slice(0, 12) };
  } catch { return { date, path: null, title: null, conclusions: [], uncertainties: [] }; }
}

function cleanMarkdownLine(line: string) { return line.replace(/^\s*[-*]\s+/, '').replace(/^\s*\d+[.)]\s+/, '').trim(); }
function truncate(value: string, limit: number) { return value.length > limit ? `${value.slice(0, limit - 1)}…` : value; }
function object(value: unknown): JsonObject { return value !== null && typeof value === 'object' && !Array.isArray(value) ? value as JsonObject : {}; }
function text(value: unknown, fallback: string | null = '') { return typeof value === 'string' ? value : fallback; }
function number(value: unknown, fallback = 0) { return typeof value === 'number' && Number.isFinite(value) ? value : fallback; }
function numberOrNull(value: unknown) { const parsed = typeof value === 'number' ? value : typeof value === 'string' && value.trim() ? Number(value) : NaN; return Number.isFinite(parsed) ? parsed : null; }
async function readJson(path: string): Promise<JsonObject | null> { try { const value: unknown = JSON.parse(await readFile(path, 'utf8')); return value !== null && typeof value === 'object' && !Array.isArray(value) ? { ...(value as JsonObject), __path: path } : null; } catch { return null; } }
async function exists(path: string) { try { await access(path); return true; } catch { return false; } }
async function selectionDirectory(root: string, date: string | null, compact: string | null) {
  for (const value of [compact, date].filter((item): item is string => Boolean(item))) { const path = join(root, value); if (await exists(path)) return path; }
  return null;
}
async function datedDirectories(parent: string) { try { return (await readdir(parent, { withFileTypes: true })).filter((entry) => entry.isDirectory() && /^\d{4}-?\d{2}-?\d{2}$/.test(entry.name)).map((entry) => entry.name).sort().reverse(); } catch { return []; } }
function splitCsv(line: string) { const values: string[] = []; let value = ''; let quoted = false; for (let index = 0; index < line.length; index += 1) { const char = line[index]; if (char === '"' && line[index + 1] === '"') { value += '"'; index += 1; } else if (char === '"') quoted = !quoted; else if (char === ',' && !quoted) { values.push(value.trim()); value = ''; } else value += char; } values.push(value.trim()); return values; }
