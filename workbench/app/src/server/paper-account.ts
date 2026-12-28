import type { PaperAccount, PaperState } from '../contracts/evidence';
import { artifact, isoDay, names, numberOf, row, stringOf, stringsOf } from './artifact-reader.ts';

function stateOf(value: unknown): PaperState | null {
  const state = row(value);
  const cash = numberOf(state?.cash);
  if (cash === null || !Array.isArray(state?.positions)) return null;
  const positions: PaperState['positions'] = [];
  for (const raw of state.positions) {
    const position = row(raw);
    const code = stringOf(position?.code);
    const shares = numberOf(position?.shares);
    if (!code || shares === null || !Number.isInteger(shares) || shares <= 0) return null;
    positions.push({ code, shares, strategy: stringOf(position?.strategy_name) });
  }
  return { cash, equity: numberOf(state.total_equity), positions };
}

function actionsOf(value: unknown): PaperAccount['actions'] {
  if (!Array.isArray(value)) return null;
  const actions: PaperAccount['actions'] = [];
  for (const raw of value) {
    const item = row(raw);
    const code = stringOf(item?.code);
    const action = stringOf(item?.action);
    if (!code || !action) return null;
    actions.push({ code, action, shares: numberOf(item?.shares), reasons: stringsOf(item?.reason_lines) });
  }
  return actions;
}

async function latest(root: string, directory: string, verification: boolean): Promise<PaperAccount> {
  const name = (await names(root, directory)).find(file => /^\d{4}-\d\d-\d\d\.json$/.test(file));
  const date = isoDay(name?.slice(0, 10));
  const source = name ? `${directory}/${name}` : directory;
  const unavailable = (issue: string): PaperAccount => ({
    date, verification, source, issue, settled: null, target: null, planFor: null, actions: null,
  });
  if (!name) return unavailable('未找到默认模拟账本');
  const record = await artifact(root, source);
  const plan = row(record?.plan);
  const settled = row(record?.settled);
  if (!record) return unavailable('最新账本不可读');
  if (!date || settled?.as_of_date !== date || plan?.decision_date !== date) {
    return unavailable('结算日、决策日或账本日期不一致');
  }
  const actual = stateOf(settled);
  if (!actual) return unavailable('结算现金或持仓不完整');
  const target = stateOf(plan.resulting_state);
  const actions = actionsOf(plan.actions);
  const planFor = stringOf(plan.plan_for);
  return {
    date, source, verification, settled: actual, target, actions, planFor,
    issue: !target || !actions || !planFor ? '次日计划不完整' : null,
  };
}

export async function scanAccounts(root: string): Promise<PaperAccount[]> {
  const accounts = [await latest(root, 'artifacts/portfolio/paper', false)];
  for (const directory of await names(root, 'artifacts', true)) {
    if (!/^paper-check-[\w-]+$/.test(directory)) continue;
    const check = await latest(root, `artifacts/${directory}/account/paper`, true);
    if (check.source.endsWith('.json')) accounts.push(check);
  }
  return accounts;
}
