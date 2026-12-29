import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { artifact, isoDay, numberOf, row, stringsOf, stringOf } from './artifact-reader.ts';
import type { DataHealthResponse } from '../contracts/cockpit';

export async function inputChecks(root: string, day: string | null) {
  const base = `artifacts/automation/sync/${day?.replaceAll('-', '')}`;
  const inputs = day ? await artifact(root, `${base}/selection_inputs.json`) : null;
  const checks: DataHealthResponse['qualityChecks'] = [];
  const ok = inputs && isoDay(inputs.target_date) === day;
  const state = day ? await artifact(root, 'artifacts/automation/daily/' + day.replaceAll('-', '') + '/state.json') : null;
  const sync = isoDay(state?.target_date) === day ? row(row(state?.stages)?.sync) : null;
  const report = stringOf(sync?.stdout_tail)?.match(/\[(OK|FAILED)\] kline: total=(\d+) ok=(\d+) updated=\d+ failed=(\d+)/);
  const excluded = stringsOf(inputs?.excluded);
  const consistent = report && ok && Number(report[2]) === inputs.pool_size && Number(report[3]) === inputs.scan_codes &&
    Number(report[4]) === excluded.length && Number(report[2]) === Number(report[3]) + excluded.length;
  checks.push({ label: 'Sync Report · 日线', state: !report ? 'unknown' : consistent && report[1] === 'OK' && !excluded.length ? 'passed' : 'warning',
    detail: report ? day + ' · ' + report[3] + '/' + report[2] + ' · 失败 ' + report[4] + (consistent ? '' : ' · 与冻结输入未核齐') : '缺同日同步统计' });
  checks.push({ label: '选股输入快照', state: !ok ? 'unknown' : inputs.degraded === false ? 'passed' : 'warning',
    detail: ok ? `${day} · 快照 ${isoDay(inputs.snapshot_date) ?? '未知'} · 排除 ${excluded.join('、') || '无记录'} · 扫描 ${numberOf(inputs.scan_codes) ?? '未知'} · ${base}/selection_inputs.json` : '无同日冻结输入' });
  for (const path of ['data/meta/failed_stocks.txt', 'data/failed_stocks.txt']) {
    const data = await readFile(join(root, path), 'utf8').catch(() => null);
    if (data === null) continue;
    const codes = data.split(/\r?\n/).map(s => s.trim()).filter(s => /^\d{6}$/.test(s));
    checks.push({ label: path.includes('/meta/') ? '元数据失败清单' : '当前失败清单', state: codes.length ? 'warning' : 'passed',
      detail: `${path} · ${codes.length} 只 ${codes.join('、')}（未归属历史批次）` });
  }
  if (checks.length === 2) checks.push({ label: '当前失败清单', state: 'unknown', detail: '未找到失败清单' });
  return checks;
}

export function closedTrades(report: Record<string, unknown>) {
  const curve = Array.isArray(report.equity_curve) ? report.equity_curve : [];
  const last = row(curve.at(-1));
  const trades = Array.isArray(report.trades) ? report.trades : [];
  return { date: isoDay(last?.date), equity: numberOf(last?.equity), total: trades.length,
    trades: trades.slice(-50).map(raw => {
      const trade = row(raw);
      return { code: stringOf(trade?.code), shares: numberOf(trade?.shares), entry: numberOf(trade?.buy_price),
        exit: numberOf(trade?.sell_price), buy: isoDay(trade?.buy_date), sell: isoDay(trade?.sell_date), fee: numberOf(trade?.fee) };
    }) };
}
