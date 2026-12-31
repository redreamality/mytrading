import assert from 'node:assert/strict';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { scanActiveMarketValue } from '../src/server/market-snapshot.ts';
import { marketChange } from '../src/ui/home-insights.ts';

test('0AMV 按日期取最近两次不同日的有效收盘，红层快照必须与当日收盘一致', async t => {
  const root = await mkdtemp(join(tmpdir(), 'market-read-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  const directory = join(root, 'active_market_value');
  await mkdir(directory);
  const series = join(directory, '0amv_daily.csv');
  const snapshot = join(directory, '0amv_regime_state.json');
  const read = () => scanActiveMarketValue('', root);
  assert.equal((await read()).state, 'missing');
  await writeFile(series, [
    '\uFEFFdate,close', '20261228,105', '2026-12-25,100', '"2026-12-28","98"',
    '2026-12-29, ', '2026-12-30,NaN', '2026-12-31,Infinity', '2026-13-01,321',
  ].join('\r\n'));
  const valid = { date: '2026-12-28', close: 98, regime: 'bear' };
  await writeFile(snapshot, JSON.stringify(valid));
  const latest = await read();
  assert.equal(latest.dataAsOf, valid.date);
  assert.equal(latest.value, 98);
  assert.deepEqual(latest.previous, { date: '2026-12-25', close: 100 });
  assert.equal(latest.regime, 'bear');
  assert.match(marketChange(latest), /减少 2.00%/);

  for (const mismatch of [{ date: '2026-12-25' }, { close: 97 }, { regime: 'unknown' }]) {
    await writeFile(snapshot, JSON.stringify({ ...valid, ...mismatch }));
    assert.equal((await read()).regime, null);
  }
  await writeFile(series, 'date,close\n2026-12-28,98');
  assert.match(marketChange(await read()), /缺少有效前收/);
  await writeFile(series, 'date,close\n2026-12-25,0\n2026-12-28,98');
  assert.match(marketChange(await read()), /缺少有效前收/);
});
