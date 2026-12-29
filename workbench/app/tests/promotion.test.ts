import assert from 'node:assert/strict';
import { test, type TestContext } from 'node:test';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { scanPromotions } from '../src/server/promotion-scan.ts';
import { scanAccounts } from '../src/server/paper-account.ts';
import { sha } from '../src/server/ledger-trail.ts';
import { inputChecks, closedTrades } from '../src/server/input-checks.ts';
import type { PaperAccount } from '../src/contracts/evidence';

async function fixture(t: TestContext) {
  const root = await mkdtemp(join(tmpdir(), 'promotion-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  async function put(file: string, value: unknown) {
    await mkdir(dirname(join(root,file)), { recursive: true });
    const raw = typeof value === 'string' ? value : JSON.stringify(value);
    await writeFile(join(root,file), raw);
    return sha(raw);
  }
  return { root, put };
}

const rules = { version: 'R1', frozen: '2022-01-01', min_trades: 5, paper_sessions: 2, max_drawdown: .2, oos_windows: 1 };
async function research(t: TestContext) {
  const { root, put } = await fixture(t);
  const config = (n: number, enabled: boolean) => put('configs/strategies.json', { demo: { enabled, params: { n } } });
  await config(3, false);
  await put('src/mytrading/strategies/__init__.py', 'from mytrading.strategies.demo import Demo');
  const version = await put('src/mytrading/strategies/demo.py', '@register("demo")\nclass Demo: pass');

  const report = 'demo.json';
  const report_sha256 = await put('artifacts/backtest/' + report, { strategy: 'demo', trades: [{ code: '000001' }] });
  const account = 'artifacts/portfolio/paper/2025-01-03.json';
  const input = { strategy: 'demo', version, params: sha('{"n":3}'), hypothesis: 'test', run: 'A', run_date: '2024-12-31',
    mode: 'execution', snapshot: 'S1', report, report_sha256, account, first_plan: 'P1', last_plan: 'P2', rules,
    checks: { disclosure: true, no_lookahead: true, first_tradable: true, coverage: true, no_signal_control: true,
      precompute_parity: true, next_open: true, fees: true, limits: true, suspension: true, capacity: true },
    windows: [2023,2024].map(y => ({ start: `${y}-01-01`, end: `${y}-12-30`, trades: 10, gain: .12, drawdown: .1, oos: y === 2024 })) };
  await put('configs/strategy-promotion.json', { owners: ['owner'], rules: { R1: rules }, runs: { A: {
    strategy: 'demo', version, params: input.params, snapshot: 'S1', report_sha256, mode: 'execution', account, first_plan: 'P1' } } });
  const accounts: PaperAccount[] = [{ source: account, verification: false, date: '2025-01-03', issue: null,
    settled: null, target: null, actions: null, planFor: null, trail: { strategy: 'demo', issue: null,
      days: [1,2].map(n => ({ date: `2025-01-0${n+1}`, plan: `P${n}`, equity: 100, cash: 50, executions: [] })) } }];
  const save = () => put('artifacts/strategy-promotion/demo.evidence.json', input);
  const digest = await save();
  const review = (decision: string, hash = digest) => put('artifacts/strategy-promotion/demo.reviews.json', {
    history: [{ decision, digest: hash, owner: 'owner', at: '2025-01-04', reason: 'review', previous: 'old' }] });
  return { input, accounts, config, review, save, read: () => scanPromotions(root, accounts) };
}

test('独立批准、配置启用、暂停与改参隔离', async t => {
  const f = await research(t);
  assert.equal((await f.read())[0].stage, '待审');
  await f.review('批准');
  assert.equal((await f.read())[0].status, '已批准未启用');
  await f.config(3,true);
  assert.equal((await f.read())[0].status, '已启用');
  await f.review('暂停');
  assert.match((await f.read())[0].status, /待暂停/);
  await f.config(3,false);
  await f.review('回退');
  assert.equal((await f.read())[0].status, '回退');
  await f.review('驳回');
  assert.equal((await f.read())[0].status, '驳回');
  await f.config(4,true);
  const [historic,current] = await f.read();
  assert.equal(historic.match,false);
  assert.equal(current.history.length,0);
  assert.equal(current.status,'历史证据待补');
});

test('重放旧审批、未来数据、无交易、缺 OOS 和信号模式均不放行', async t => {
  const f = await research(t);
  await f.config(3,true);
  await f.review('批准');
  for (const mutate of [() => { f.input.checks.no_lookahead = false; }, () => { f.input.windows[0].trades = 0; },
    () => { f.input.windows.pop(); }, () => { f.input.mode = 'signal'; }]) {
    const before = structuredClone(f.input);
    mutate(); await f.save();
    const [p] = await f.read();
    assert.notEqual(p.stage,'待审'); assert.equal(p.history.length,0);
    Object.assign(f.input,before);
  }
});

test('验证账户、净值断档与回撤超限不能完成模拟观察', async t => {
  const f = await research(t);
  const account = f.accounts[0];
  account.verification = true;
  assert.equal((await f.read())[0].stage,'模拟观察');
  account.verification = false;
  account.trail!.issue = '断档';
  assert.equal((await f.read())[0].stage,'模拟观察');
  account.trail!.issue = null;
  account.trail!.days[1].equity = 70;
  assert.match((await f.read())[0].issues.join(),/回撤/);
});

test('Python 账本浮点签名与日历核验，篡改后不得展示当前余额', async t => {
  const { root, put } = await fixture(t);
  const path = 'artifacts/portfolio/paper/2025-01-02.json';
  const day = `{"parameters":{"strategy":"demo"},"source_plan":null,
    "settled":{"as_of_date":"2025-01-02","cash":100.0,"total_equity":100.0,"positions":[]},
    "plan":{"decision_date":"2025-01-02"},"executions":[],
    "plan_id":"6d7aad3a5fd89a449f14f03f289a87ba90c33370c362a1efd6b7e7aca65a328f"}`;
  await put(path,day);
  assert.match((await scanAccounts(root))[0].issue!,/日历/);
  await put('data/index/sh000001.csv','date,close\n2025-01-02,100\n');
  const [account] = await scanAccounts(root);
  assert.equal(account.trail?.days.length,1);
  assert.equal(account.settled?.cash,100);
  await put(path,day.replace('100.0','200.0'));
  assert.equal((await scanAccounts(root))[0].settled,null);
});

test('同步成功但冻结股票池不一致；回测不推断缺失费用', async t => {
  const { root, put } = await fixture(t);
  const target_date = '2025-01-02';
  await put('artifacts/automation/daily/20250102/state.json', { target_date, stages: { sync: {
    stdout_tail: '[OK] kline: total=10 ok=10 updated=10 failed=0' } } });
  await put('artifacts/automation/sync/20250102/selection_inputs.json', { target_date, scan_codes: 8, pool_size: 10 });
  assert.equal((await inputChecks(root,target_date))[0].state,'warning');
  const report = closedTrades({ trades: [{ code: '000001', shares: 300 }], equity_curve: [{ date: target_date, equity: 900 }] });
  assert.equal(report.trades[0].fee,null);
  assert.equal(report.equity,900);
});

test('审核截止日之后继续跟踪同一账户，后续回撤触发待暂停', async t => {
  const f = await research(t);
  await f.config(3,true);
  await f.review('批准');
  const account = f.accounts[0];
  account.date = '2025-01-06';
  account.source = 'artifacts/portfolio/paper/2025-01-06.json';
  const day = { date: account.date, plan: 'P3', equity: 110, cash: 50, executions: [] };
  account.trail!.days.push(day);
  assert.equal((await f.read())[0].status,'已启用');
  day.equity = 70;
  const [p] = await f.read();
  assert.match(p.status,/待暂停/);
  assert.equal(p.account,account.source);
});

test('核对先卖后买的拒绝记录，重复扫描不记两次；交易日断档停在前日', async t => {
  const { root, put } = await fixture(t);
  const path = 'artifacts/portfolio/paper/';
  const dates = ['2025-01-03','2025-01-06'];
  await put('data/index/sh000001.csv', 'date,close\n2025-01-03,10\n2025-01-06,10');
  let previous: string | null = null;
  for (const [i,date] of dates.entries()) {
    const executions = i ? ['sell','buy'].map((action,j) => ({ action, cash_delta: 0, code: j ? '000002' : '000001',
      fee: 0, filled: 0, open: 10, price: null, reason: j ? 'capacity' : 'limit_down', requested: 100 })) : [];
    const record = { executions, parameters: { strategy: 'demo' }, plan: { actions: [], decision_date: date },
      settled: { as_of_date: date, cash: 50, positions: [{ code: '000001', shares: 100 }],
        previous_state_date: dates[i-1] ?? null, total_equity: 1050 }, source_plan: previous };
    const plan_id = sha(JSON.stringify(record).replaceAll(':', ': ').replaceAll(',', ', '));
    await put(path + date + '.json', { ...record, plan_id });
    previous = plan_id;
  }
  const [a] = await scanAccounts(root);
  assert.deepEqual(a.trail?.days[1].executions.map(o => o.reason), ['limit_down','capacity']);
  assert.equal(a.settled?.cash,50);
  assert.deepEqual((await scanAccounts(root))[0],a);
  await put('data/index/sh000001.csv','date,close\n2025-01-03,10\n2025-01-04,10\n2025-01-06,10');
  const [broken] = await scanAccounts(root);
  assert.equal(broken.settled,null);
  assert.equal(broken.trail?.days.at(-1)?.date,dates[0]);
});
