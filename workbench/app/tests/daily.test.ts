import assert from 'node:assert/strict';
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { test } from 'node:test';
import { buildDaily } from '../src/server/daily-cockpit.ts';
import { scanDaily } from '../src/server/daily.ts';
import type { RepositoryScan } from '../src/server/repository.ts';
import { scanAccounts } from '../src/server/paper-account.ts';

async function put(root: string, path: string, value: unknown) {
  const target = join(root, path);
  await mkdir(join(target, '..'), { recursive: true });
  await writeFile(target, typeof value === 'string' ? value : JSON.stringify(value));
}

test('休市报告、上批候选和研究错误按各自日期显示，排除异日证据', async t => {
  const root = await mkdtemp(join(tmpdir(), 'desk-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  const day = '2026-12-25';
  const sync = 'artifacts/automation/sync/20261225';
  await put(root, 'artifacts/automation/daily/20261227/state.json', {
    target_date: '2026-12-27', status: 'complete', stages: { report: { status: 'ok', command: ['private'] } },
  });
  await put(root, 'artifacts/automation/sync/20261227/run_report.md', '# 2026-12-27 休市');
  await put(root, 'artifacts/selection/selection_result_20261225.csv', '\uFEFF股票代码,计划止损价\n002010,\n');
  await put(root, 'docs/research/selection-20261224.md', '# 上次研究\n旧结论');
  await put(root, `${sync}/research_002010.md`, '# 公司研究\n当日摘录');
  await put(root, `${sync}/research_verification.json`, { target_date: day, record_count: 0, errors: { '002010': '失败' } });
  const signal = { strategy: 's1', code: '002010', date: day, single_stock_confirmed: true, rationale: ['理由'] };
  await put(root, `${sync}/signal_evidence.json`, {
    target_date: day, ok: true, results: [signal, { ...signal, date: '2026-12-24' }],
  });
  const scan = await scanDaily(root, day);
  assert.equal(scan.targetDate, '2026-12-27');
  assert.match(scan.run.report!, /休市/);
  assert.deepEqual(scan.run.stages, [{ id: 'report', status: 'ok', seconds: null }]);
  assert.equal(scan.selection.date, day);
  assert.equal(scan.selection.picks[0].stopPrice, null);
  assert.equal(scan.evidence.signals.length, 1);
  assert.equal(scan.evidence.errors['002010'], '失败');
  assert.equal(scan.evidence.researched, 0);
  assert.deepEqual(scan.documents.map(doc => doc.date), [day, '2026-12-24']);
  assert.equal(scan.documents[0].excerpt, '当日摘录');
  assert.equal(scan.research.path, null);
  await put(root, `${sync}/signal_evidence.json`, { target_date: '2026-12-24', results: [signal] });
  assert.equal((await scanDaily(root, day)).evidence.signals.length, 0);
});

test('默认账本与验证账本隔离，不从计划或损坏记录推断成交', async t => {
  const root = await mkdtemp(join(tmpdir(), 'desk-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  const date = '2026-12-18';
  const session = {
    settled: { as_of_date: date, cash: 3000, positions: [{ code: '000001', shares: 100 }] },
    plan: { decision_date: date, plan_for: 'next', actions: [{ action: 'buy', code: '000002', shares: 200 }],
      resulting_state: { cash: 500, positions: [{ code: '000002', shares: 200 }] } },
  };
  await put(root, `artifacts/paper-check-1219/account/paper/${date}.json`, session);
  const [missing, check] = await scanAccounts(root);
  assert.equal(missing.settled, null);
  assert.equal(check.verification, true);
  assert.equal(check.settled?.cash, 3000);
  assert.equal(check.settled?.positions[0].code, '000001');
  assert.equal(check.target?.positions[0].code, '000002');
  assert.equal(check.actions?.[0].shares, 200);
  await put(root, `artifacts/portfolio/paper/${date}.json`, session);
  await put(root, 'artifacts/portfolio/paper/2026-12-21.json', session);
  const [invalid] = await scanAccounts(root);
  assert.equal(invalid.settled, null);
  assert.match(invalid.issue!, /不一致/);
});

test('每日扫描按目标日读取选股、候选和研究结论', async () => {
  const root = await mkdtemp(join(tmpdir(), 'mytrading-daily-'));
  try {
    const selectionDir = join(root, 'artifacts', 'selection', '20260922');
    await mkdir(selectionDir, { recursive: true });
    await mkdir(join(root, 'docs', 'research'), { recursive: true });
    await writeFile(join(selectionDir, 'summary.json'), JSON.stringify({ date: '2026-09-22', total_stocks: 3290, strategies: { bbi_kdj: { picks_count: 1, elapsed_seconds: 2.5 }, blocked_strategy: { picks_count: 0, metadata: { red_layer_gate: { filtered_count: 4, last_decisions: { '2026-09-22': { allowed: false, reason: '红层阻断' } } } } } } }));
    await writeFile(join(selectionDir, 'bbi_kdj.json'), JSON.stringify({ picks: ['600255'] }));
    await writeFile(join(selectionDir, 'blocked_strategy.json'), JSON.stringify({ picks: [] }));
    await writeFile(join(root, 'artifacts', 'selection', 'selection_result_20260922.csv'), '股票名称,股票代码,选择器,计划止损价,盈亏比,市值(亿元)\n鑫科材料,600255,少妇战法稳定版,3.55,2.0444,65.74\n', 'utf8');
    await writeFile(join(root, 'docs', 'research', 'selection-20260922-full-company-research.md'), '# 当日研究\n\n### 研究结论与主要不确定性\n\n#### 简短结论\n\n候选基本面需要继续观察。\n\n#### 主要不确定性\n\n- 订单规模尚未量化。\n', 'utf8');
    const scan = await scanDaily(root, '2026-09-22');
    assert.equal(scan.selection.strategies.reduce((sum, item) => sum + item.candidates, 0), 1);
    assert.equal(scan.selection.picks[0]?.code, '600255');
    assert.equal(scan.selection.strategies.find((item) => item.id === 'blocked_strategy')?.state, 'blocked');
    assert.equal(scan.research.conclusions[0]?.text, '候选基本面需要继续观察。');
    assert.deepEqual(scan.research.uncertainties, ['订单规模尚未量化。']);
    const daily = buildDaily({ root, daily: scan } as RepositoryScan);
    assert.equal(daily.selection.state, 'passed');
    assert.equal(daily.research.state, 'passed');
  } finally {
    await rm(root, { recursive: true, force: true });
  }
});

test('披露日晚于选股日的研究不能计入已核验数量', async t => {
  const root = await mkdtemp(join(tmpdir(), 'desk-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  const sync = 'artifacts/automation/sync/20261225';
  const date = '2026-12-25';
  const text = '[2026-12-26 公告](https://example.org/report)';
  const { createHash } = await import('node:crypto');
  await put(root, `${sync}/research_000001.md`, text);
  await put(root, `${sync}/research_verification.json`, { target_date: date, record_count: 1,
    reports: [{ code: '000001', sha256: createHash('sha256').update(text).digest('hex') }] });
  const { evidence } = await scanDaily(root, date);
  assert.equal(evidence.researched, 0);
  assert.match(evidence.errors['000001'], /披露日期/);
});
