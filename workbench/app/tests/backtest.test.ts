// ABOUTME: 验证回测实验室响应在跨端边界上的最小结构。

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { isBacktestLabResponse } from '../src/contracts/cockpit.ts';

test('回测实验室接受完整的数组响应', () => {
  assert.equal(isBacktestLabResponse({
    checkedAt: '2026-09-21T15:00:00.000Z',
    reportCount: 1,
    strategyCount: 1,
    reports: [],
    experiments: [],
    dashboardCount: 0,
    dashboards: [],
    usefulness: [],
    windows: [],
  }), true);
});

test('回测实验室拒绝缺失或错误类型的响应', () => {
  assert.equal(isBacktestLabResponse({ reports: [], experiments: [], windows: [] }), false);
  assert.equal(isBacktestLabResponse({ checkedAt: 'now', reportCount: '1', strategyCount: 1, reports: [], experiments: [], dashboardCount: 0, dashboards: [], usefulness: [], windows: [] }), false);
  assert.equal(isBacktestLabResponse(null), false);
});
