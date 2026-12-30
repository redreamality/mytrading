// ABOUTME: 组装本地研究 cockpit 的只读 HTTP 契约。

import { readFile } from 'node:fs/promises';
import { extname, isAbsolute, join, relative, resolve, sep } from 'node:path';
import type { WorkbenchServer } from '../../sdk/runtime.mjs';
import type { AppInfo } from '../contracts/app';
import { buildBacktestLab, buildDataHealth, buildOverview } from './cockpit';
import { buildDaily } from './daily-cockpit';
import { buildHome } from './home';
import { scanRepository } from './repository';
import { WorkbenchHostError } from '../../sdk/host.mjs';

export function registerAppRoute(app: WorkbenchServer): void {
  // 同一轮页面刷新并发加载三个视图，完成后即释放，下一次刷新仍读磁盘。
  let pending: ReturnType<typeof scanRepository> | undefined;
  const snapshot = () => pending ??= scanRepository().finally(() => { pending = undefined; });
  app.route('GET', '/api/app', async (): Promise<AppInfo> => {
    let platform: AppInfo['platform'] = 'connected';
    try { await app.host.capabilities.list(); }
    catch (error) {
      platform = error instanceof WorkbenchHostError && error.code === 'HOST_NOT_CONNECTED' ? 'not-connected' : 'unavailable';
    }
    return { name: app.manifest.name, version: app.manifest.version, platform };
  });
  app.route('GET', '/api/overview', async () => buildOverview(app.database, await snapshot()));
  app.route('GET', '/api/daily', async () => buildDaily(await snapshot()));
  app.route('GET', '/api/home', async () => buildHome(await snapshot()));
  app.route('GET', '/api/data-health', async () => buildDataHealth(await snapshot()));
  app.route('GET', '/api/backtests', async () => {
    const scan = await snapshot();
    const targetDate = typeof scan.sync?.target_date === 'string' ? scan.sync.target_date : null;
    return buildBacktestLab(scan, targetDate);
  });
  app.route('GET', '/api/backtests/report/:name', async ({ params }) => {
    const scan = await scanRepository();
    return readBacktestHtml(scan.root, params.name);
  });
  app.route('GET', '/api/backtests/report', async ({ url }) => {
    const scan = await scanRepository();
    return readBacktestHtml(scan.root, url.searchParams.get('path') ?? '');
  });
  app.route('GET', '/api/runs', async ({ database }) => database.prepare('SELECT id,kind,run_date,status,source_path,updated_at FROM cockpit_runs ORDER BY COALESCE(run_date, \'\') DESC, updated_at DESC LIMIT 100').all());
}

async function readBacktestHtml(root: string, requestedPath: string): Promise<Response> {
  const base = resolve(root, 'artifacts', 'backtest');
  if (!requestedPath || extname(requestedPath).toLowerCase() !== '.html' || requestedPath.includes('\0')) return new Response('REPORT_NOT_ALLOWED', { status: 400 });
  const path = resolve(base, requestedPath);
  const relativePath = relative(base, path);
  if (isAbsolute(relativePath) || relativePath === '..' || relativePath.startsWith(`..${sep}`)) return new Response('REPORT_NOT_ALLOWED', { status: 400 });
  try { return new Response(await readFile(path), { headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' } }); }
  catch { return new Response('REPORT_NOT_FOUND', { status: 404 }); }
}
