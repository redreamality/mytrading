import type { Promotion, Review } from '../contracts/promotion';
import type { PaperAccount } from '../contracts/evidence';
import { isoDay, numberOf, row, stringOf, type JsonRow } from './artifact-reader.ts';

const checks = ['disclosure', 'no_lookahead', 'first_tradable', 'coverage', 'no_signal_control',
  'precompute_parity', 'next_open', 'fees', 'limits', 'suspension', 'capacity'];

export function reviewHistory(raw: unknown, digest: string, owners: string[]): Review[] {
  if (!Array.isArray(raw)) return [];
  const history: Review[] = [];
  for (const value of raw) {
    const r = row(value);
    const owner = stringOf(r?.owner), at = stringOf(r?.at), reason = stringOf(r?.reason);
    const decision = stringOf(r?.decision), previous = stringOf(r?.previous);
    if (!owner || !owners.includes(owner) || !at || !Number.isFinite(Date.parse(at)) || !reason ||
      r?.digest !== digest || !decision || !['批准', '驳回', '暂停', '回退'].includes(decision) ||
      (decision === '回退' && !previous) || (history.length && Date.parse(at) <= Date.parse(history.at(-1)!.at))) return [];
    history.push({ owner, at, reason, decision, previous });
  }
  return history;
}

export function assess(p: Promotion, input: JsonRow, accounts: PaperAccount[]) {
  const rules = row(input.rules), facts = row(input.checks);
  const minTrades = numberOf(rules?.min_trades), minDays = numberOf(rules?.paper_sessions);
  const maxLoss = numberOf(rules?.max_drawdown), minOos = numberOf(rules?.oos_windows);
  const missing = checks.filter(k => facts?.[k] !== true);
  if (!p.hypothesis || !p.run || !p.snapshot || !p.report || !p.version || !p.params) p.issues.push('缺假设、运行、版本、快照或报告');
  if (p.issues.length) return;
  p.stage = '可复现实验';
  if (missing.length) p.issues.push(`待核验：${missing.join('、')}`);
  if (input.mode !== 'execution') p.issues.push('仅信号研究或未声明成交口径');
  if (!p.rules || !minTrades || !minDays || !minOos || maxLoss === null || maxLoss < 0 || maxLoss > 1 ||
      ![minTrades, minDays, minOos].every(n => Number.isInteger(n) && n > 0) ||
      !isoDay(rules?.frozen) || !isoDay(input.run_date) || isoDay(rules?.frozen)! >= isoDay(input.run_date)!) {
    p.issues.push('预设门槛待定或未提前冻结');
    return;
  }
  for (const raw of Array.isArray(input.windows) ? input.windows : []) {
    const w = row(raw), start = isoDay(w?.start), end = isoDay(w?.end);
    const trades = numberOf(w?.trades), gain = numberOf(w?.gain), drawdown = numberOf(w?.drawdown);
    if (!start || !end || start > end || end > isoDay(input.run_date)! || trades === null || !Number.isInteger(trades) ||
        gain === null || drawdown === null || drawdown < 0 || typeof w?.oos !== 'boolean') {
      p.issues.push('窗口记录不完整'); return;
    }
    p.windows.push({ start, end, trades, gain, drawdown, oos: w.oos });
    if (trades < minTrades || drawdown > maxLoss) p.issues.push(`${start} 交易数或回撤不达标`);
  }
  const train = p.windows.filter(w => !w.oos), oos = p.windows.filter(w => w.oos).sort((a,b) => a.start.localeCompare(b.start));
  if (!train.length || oos.length < minOos || new Set(p.windows.map(w => w.start.slice(0,4))).size < 2 ||
    oos.some((w,i) => train.some(t => t.end >= w.start) || (i > 0 && oos[i-1].end >= w.start))) {
    p.issues.push('缺跨年独立 OOS 或窗口重叠');
  }
  p.stage = '跨窗口与 OOS 验证';
  if (p.issues.length) return;
  p.stage = '模拟观察';
  const trail = accounts.find(a => !a.verification && a.source === p.account)?.trail;
  if (!trail || trail.issue || trail.strategy !== p.strategy || trail.days.length < minDays ||
      trail.days[0]?.plan !== input.first_plan || trail.days.findIndex(d => d.plan === input.last_plan) + 1 < minDays ||
      trail.days[0]?.date <= oos.at(-1)!.end) {
    p.issues.push('同版本模拟账本、连续净值或观察期不足'); return;
  }
  let peak = 0;
  for (const day of trail.days) {
    peak = Math.max(peak, day.equity);
    if (peak <= 0 || 1 - day.equity / peak > maxLoss) { p.issues.push('模拟回撤超限'); return; }
  }
  p.stage = '待审';
}
