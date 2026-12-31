import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { ActiveMarketValue } from '../contracts/home';
import { artifact, isoDay, splitCsv } from './artifact-reader.ts';

export async function scanActiveMarketValue(root: string, external = process.env.MYTRADING_DATA_ROOT): Promise<ActiveMarketValue> {
  // 旧预览接受仓库目录，Python 的 MYTRADING_DATA_ROOT 则直接指向行情目录。
  const dataRoot = external && existsSync(join(external, 'active_market_value'))
    ? external : join(external || root, 'data');
  const directory = join(dataRoot, 'active_market_value');
  const source = join(directory, '0amv_daily.csv');
  const csv = await readFile(source, 'utf8').catch(() => '');
  const lines = csv.replace(/^\uFEFF/, '').split(/\r?\n/);
  const header = splitCsv(lines.shift() ?? '').map(column => column.toLowerCase());
  const dates = header.indexOf('date'), closes = header.indexOf('close');
  const prices = new Map<string, number>();
  for (const line of lines) {
    const fields = splitCsv(line);
    const day = isoDay(fields[dates]);
    const close = fields[closes];
    if (day && close && Number.isFinite(Number(close))) prices.set(day, Number(close));
  }
  const days = [...prices.keys()].sort();
  const date = days.at(-1), prior = days.at(-2);
  if (!date) return { value: null, dataAsOf: null, source, state: 'missing' };

  const value = prices.get(date)!;
  const previous = prior ? { date: prior, close: prices.get(prior)! } : null;
  const state = await artifact(directory, '0amv_regime_state.json');
  const regime = state && isoDay(state.date) === date && state.close === value &&
    (state.regime === 'bull' || state.regime === 'bear') ? state.regime : null;
  return { value, dataAsOf: date, source, state: 'valid', previous, regime };
}
