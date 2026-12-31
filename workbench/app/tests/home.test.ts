import assert from 'node:assert/strict';
import { test } from 'node:test';
import { buildHome } from '../src/server/home.ts';
import { holdingAction } from '../src/ui/home-insights.ts';
import type { RepositoryScan } from '../src/server/repository.ts';

function scan(run: Partial<RepositoryScan['daily']['run']>, selectionDate = '2026-12-29', candidates = 0): RepositoryScan {
  return {
    activeMarketValue: { state: 'valid', value: 1216.445, dataAsOf: '2026-12-29', source: 'data/active_market_value/0amv_daily.csv' },
    daily: {
      accounts: [{ verification: false, source: 'artifacts/portfolio/paper/2026-12-29.json', date: '2026-12-29', issue: null, settled: null, target: null, planFor: null, actions: null }],
      run: { date: '2026-12-29', status: 'complete', stages: [], source: null, report: null, completion: { task: true, delivery: false, degraded: true }, ...run },
      selection: { date: selectionDate, totalStocks: 0, summaryPath: null, resultPath: null, picks: [], strategies: candidates ? [{ id: 's', candidates, elapsedSeconds: null, state: 'succeeded', filteredCount: 0, gateReason: null, path: null }] : [] },
      promotions: [], documents: [], evidence: { source: null, signals: [], issue: null, researched: null, errors: {} },
      targetDate: selectionDate, research: { date: selectionDate, path: null, title: null, conclusions: [], uncertainties: [] },
    },
  } as RepositoryScan;
}

test('北京时间 09:00 至 15:00 默认折叠，刷新不影响服务端状态', () => {
  const nine = buildHome(scan({ date: '2026-12-30', status: 'running' }, '2026-12-29'), new Date('2026-12-30T01:00:00Z'));
  const fifteen = buildHome(scan({ date: '2026-12-30', status: 'running' }, '2026-12-29'), new Date('2026-12-30T07:00:00Z'));
  assert.equal(nine.sync.foldedByDefault, true);
  assert.equal(fifteen.sync.foldedByDefault, false);
  assert.equal(nine.sync.state, 'syncing');
  assert.equal(nine.sync.displayDate, '2026-12-29');
});

test('16:00 未完成保留上一完整日，完成零候选才一次切换', () => {
  const syncing = buildHome(scan({ date: '2026-12-30', status: 'running' }, '2026-12-29', 3), new Date('2026-12-30T08:00:00Z'));
  assert.equal(syncing.sync.state, 'syncing');
  assert.equal(syncing.sync.displayDate, '2026-12-29');
  const complete = buildHome(scan({ date: '2026-12-30', status: 'complete', completion: { task: true, delivery: false, degraded: true } }, '2026-12-30'), new Date('2026-12-30T08:00:00Z'));
  assert.equal(complete.sync.state, 'completed');
  assert.equal(complete.sync.displayDate, '2026-12-30');
  assert.equal(complete.sync.candidates, 0);
});

test('失败、停滞、周末与缺账本均明确标注', () => {
  const failed = buildHome(scan({ date: '2026-12-30', status: 'failed', completion: { task: false, delivery: false, degraded: true } }), new Date('2026-12-30T08:00:00Z'));
  assert.equal(failed.sync.state, 'failed');
  const stalled = buildHome(scan({ date: '2026-12-30', status: 'unknown' }), new Date('2026-12-30T10:00:00Z'));
  assert.equal(stalled.sync.state, 'stalled');
  const weekend = buildHome(scan({ date: '2026-12-26', status: 'complete' }), new Date('2026-12-27T01:00:00Z'));
  assert.equal(weekend.sync.state, 'holiday');
  const missingScan = scan({});
  missingScan.daily.accounts[0].issue = '未找到默认模拟账本';
  const missing = buildHome(missingScan, new Date('2026-12-30T01:00:00Z'));
  assert.equal(missing.holdings.state, 'missing-ledger');
  assert.equal(missing.holdings.items.length, 0);
});

test('settled 持仓缺少授权报价时不冒充保留或计划动作', () => {
  const value = scan({});
  value.daily.accounts[0].settled = { cash: 1000, equity: 2000, positions: [{ code: '000001', shares: 100, cost: 10, strategy: 's' }] };
  value.daily.accounts[0].actions = [{ code: '000001', action: 'sell', shares: 100, reasons: ['计划动作'] }];
  const home = buildHome(value, new Date('2026-12-30T01:00:00Z'));
  assert.equal(home.holdings.state, 'pending-quote');
  assert.equal(home.holdings.items[0].action, null);
  assert.equal(home.holdings.items[0].quoteState, 'missing');
  assert.equal(holdingAction(home.holdings.items[0]), '待核');
});

test('报价过期、时间或规则依据缺失，均不展示行动结论', () => {
  const item = {
    code: '000001', shares: 200, cost: 12, action: '卖一半', quote: 13,
    quoteAt: '2026-12-30T10:00:00+08:00', quoteState: 'live', reason: '触发减仓规则',
  } as const;
  assert.equal(holdingAction(item), '卖半');
  assert.equal(holdingAction({ ...item, quoteState: 'stale' }), '报价过期');
  assert.equal(holdingAction({ ...item, quoteAt: null }), '待核');
  assert.equal(holdingAction({ ...item, reason: '' }), '待核');
  assert.equal(holdingAction({ ...item, quote: null, action: '保留' }), '待核');
});
