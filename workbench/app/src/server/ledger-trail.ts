import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import type { Execution, Trail } from '../contracts/promotion';
import { isoDay, numberOf, row, stringOf } from './artifact-reader.ts';

export const sha = (text: string) => createHash('sha256').update(text).digest('hex');

// Python 的账本摘要区分 1 与 1.0，不能把读到的数字重新 stringify。
function fingerprint(text: string) {
  const number = Symbol();
  const data = JSON.parse(text, (_key, value, ctx?: { source?: string }) =>
    typeof value === 'number' ? { [number]: ctx?.source } : value);
  delete data.plan_id;
  function encode(value: unknown): string {
    if (Array.isArray(value)) return `[${value.map(encode).join(', ')}]`;
    if (value && typeof value === 'object' && number in value) return String(value[number]);
    const obj = row(value);
    if (!obj) return JSON.stringify(value);
    return `{${Object.keys(obj).sort().map(k => `${JSON.stringify(k)}: ${encode(obj[k])}`).join(', ')}}`;
  }
  return sha(encode(data));
}

function orders(raw: unknown): Execution[] | null {
  if (!Array.isArray(raw)) return null;
  const result: Execution[] = [];
  for (const item of raw) {
    const r = row(item);
    const code = stringOf(r?.code), action = stringOf(r?.action), reason = stringOf(r?.reason);
    const requested = numberOf(r?.requested), filled = numberOf(r?.filled), price = numberOf(r?.price);
    const fee = numberOf(r?.fee), delta = numberOf(r?.cash_delta);
    if (!code || !action || !reason || !['sell', 'trim', 'buy'].includes(action) ||
      (action !== 'buy' && result.some(o => o.action === 'buy')) ||
      requested === null || requested <= 0 || filled === null || filled < 0 || filled > requested ||
      fee === null || fee < 0 || delta === null || (filled && (!price || price <= 0)) ||
      (reason !== 'suspended' && (numberOf(r?.open) ?? 0) <= 0)) return null;
    result.push({ code, action, reason, requested, filled, price, fee, delta });
  }
  return result;
}

export async function readTrail(root: string, directory: string, files: string[]): Promise<Trail> {
  const trail: Trail = { days: [], issue: null, strategy: null };
  const stop = (issue: string) => ({ ...trail, issue });
  const csv = await readFile(join(root, 'data/index/sh000001.csv'), 'utf8').catch(() => '');
  const [header, ...lines] = csv.replace(/^\uFEFF/, '').split(/\r?\n/);
  const column = header.split(',').indexOf('date');
  const calendar = [...new Set(lines.map(line => isoDay(line.split(',')[column])).filter(Boolean))].sort();
  let parameters: string | undefined;
  for (const file of [...files].sort()) {
    const date = isoDay(file.slice(0, 10));
    try {
      const text = await readFile(join(root, directory, file), 'utf8');
      const record = row(JSON.parse(text));
      const state = row(record?.settled), plan = row(record?.plan), params = row(record?.parameters);
      const equity = numberOf(state?.total_equity), cash = numberOf(state?.cash);
      const previous = trail.days.at(-1);
      if (state && Array.isArray(state.positions) && state.positions.some(raw => {
        const pos = row(raw), shares = numberOf(pos?.shares);
        return !stringOf(pos?.code) || !shares || !Number.isInteger(shares) || shares < 0;
      })) return stop(file + ' 持仓格式错误');
      if (!date || !record || !params || !state || !plan || !Array.isArray(state.positions) ||
          state.as_of_date !== date || plan.decision_date !== date || equity === null || cash === null ||
          !stringOf(record.plan_id) || record.plan_id !== fingerprint(text)) return stop(`${file} 账本校验失败`);
      if (record.source_plan !== (previous?.plan ?? null) || (previous &&
          (state.previous_state_date !== previous.date || parameters !== JSON.stringify(params)))) {
        return stop(`${date} 前序计划、日期或参数不一致`);
      }
      const index = calendar.indexOf(date);
      if (index < 0 || (previous && calendar[index - 1] !== previous.date)) return stop(`${date} 交易日历缺失或结算断档`);
      const executions = orders(record.executions);
      if (!executions) return stop(`${date} 开盘价或成交记录待核`);
      parameters = JSON.stringify(params);
      trail.strategy = stringOf(params.strategy);
      trail.days.push({ date, plan: record.plan_id, equity, cash, executions });
    } catch { return stop(`${file} 不可读`); }
  }
  return trail;
}
