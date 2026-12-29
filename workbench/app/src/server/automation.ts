import { sha } from './ledger-trail.ts';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { AutomationRun, EvidenceBatch } from '../contracts/evidence';
import { artifact, isoDay, names, numberOf, row, stringOf, stringsOf } from './artifact-reader.ts';

const syncDir = (date: string) => `artifacts/automation/sync/${date.replaceAll('-', '')}`;
const flag = (value: unknown) => typeof value === 'boolean' ? value : null;

export async function latestRun(root: string): Promise<AutomationRun> {
  const daily = 'artifacts/automation/daily';
  const dirs = await names(root, daily, true);
  const sync = await names(root, 'artifacts/automation/sync', true);
  const day = [...dirs, ...sync].filter(s => /^\d{8}$/.test(s) && isoDay(s)).sort().at(-1);
  const date = isoDay(day);
  const source = day ? `${daily}/${day}/state.json` : null;
  const state = source ? await artifact(root, source) : null;
  const valid = date && isoDay(state?.target_date) === date ? state : null;
  const stages = Object.entries(row(valid?.stages) ?? {}).map(([id, value]) => ({
    id, status: stringOf(row(value)?.status) ?? 'unknown', seconds: numberOf(row(value)?.seconds),
  }));
  const summary = date ? await artifact(root, `${syncDir(date)}/completion_verification.json`) : null;
  const completion = summary && isoDay(summary.target_date) === date ? {
    task: flag(summary.task_complete), delivery: flag(summary.notification_complete), degraded: flag(summary.degraded),
  } : null;
  let report = null;
  if (date) {
    const path = join(root, syncDir(date), 'run_report.md');
    const text = await readFile(path, 'utf8').catch(() => '');
    if (text.trimStart().startsWith(`# ${date}`)) report = text.trim().slice(0, 800);
  }
  return { date, status: stringOf(valid?.status), stages, source, report, completion };
}

export async function readEvidence(root: string, date: string | null): Promise<EvidenceBatch> {
  const source = date ? `${syncDir(date)}/signal_evidence.json` : null;
  const batch: EvidenceBatch = { source, signals: [], issue: null, researched: null, errors: {} };
  if (!source || !date) return { ...batch, issue: '无选股日期' };
  const research = await artifact(root, `${syncDir(date)}/research_verification.json`);
  if (research && isoDay(research.target_date) === date) {
    batch.researched = numberOf(research.record_count);
    if (Array.isArray(research.reports)) {
      const valid = new Set<string>();
      for (const report of research.reports) {
        const item = row(report), code = stringOf(item?.code);
        if (!code || !/^\d{6}$/.test(code)) continue;
        const file = join(root, syncDir(date), 'research_' + code + '.md');
        const text = (await readFile(file, 'utf8').catch(() => '')).replaceAll('\r\n', '\n');
        const dates = [...text.matchAll(/\[(\d{4}-\d\d-\d\d)[^\]]*\]\(https?:/g)].map(m => isoDay(m[1]));
        if (!text || sha(text) !== item?.sha256 || !dates.length || dates.some(d => !d || d > date)) {
          batch.errors[code] = '逐股来源摘要或披露日期待核';
        } else valid.add(code);
      }
      batch.researched = valid.size;
    }
    for (const [code, error] of Object.entries(row(research.errors) ?? {})) {
      if (/^\d{6}$/.test(code) && typeof error === 'string') batch.errors[code] = error;
    }
  }
  const evidence = await artifact(root, source);
  if (!evidence || !Array.isArray(evidence.results)) return { ...batch, issue: '同日信号证据缺失或不可读' };
  if (isoDay(evidence.target_date) !== date) return { ...batch, issue: '信号证据日期不符' };
  if (evidence.ok !== true) batch.issue = '信号文件未通过整体验证';
  for (const raw of evidence.results) {
    const signal = row(raw);
    const code = stringOf(signal?.code);
    const strategy = stringOf(signal?.strategy);
    if (!signal || !code || !strategy || isoDay(signal.date) !== date) {
      batch.issue = '已排除日期不符或字段不全的记录';
      continue;
    }
    batch.signals.push({
      code, strategy, confirmed: flag(signal.single_stock_confirmed),
      close: numberOf(signal.close), rationale: stringsOf(signal.rationale),
    });
  }
  return batch;
}
