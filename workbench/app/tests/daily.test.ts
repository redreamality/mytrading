import assert from 'node:assert/strict';
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { test } from 'node:test';
import { buildDaily } from '../src/server/daily-cockpit.ts';
import { scanDaily } from '../src/server/daily.ts';
import type { RepositoryScan } from '../src/server/repository.ts';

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
