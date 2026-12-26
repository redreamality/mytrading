import { access, readdir, stat } from 'node:fs/promises';
import { dirname, join, relative } from 'node:path';

export interface BacktestDashboardScan {
  id: string; kind: 'trade-dashboard' | 'dashboard' | 'index'; label: string;
  folder: string; fileName: string; relativePath: string; strategy: string | null;
  periodStart: string | null; periodEnd: string | null; htmlPath: string;
  relatedReportPath: string | null; sourceJsonPath: string | null; lastModified: string | null; size: number;
}

export async function scanBacktestDashboards(base: string): Promise<BacktestDashboardScan[]> {
  const files = await collectHtmlFiles(base);
  const dashboards: BacktestDashboardScan[] = [];
  for (const htmlPath of files) {
    const fileName = htmlPath.split(/[\\/]/).pop() ?? '';
    const kind = dashboardKind(fileName);
    if (!kind) continue;
    const identity = dashboardIdentity(fileName);
    const relativePath = relative(base, htmlPath).replaceAll('\\', '/');
    const folder = dirname(relativePath).replaceAll('\\', '/') || '.';
    const relatedReportPath = fileName.endsWith('_trade_dashboard.html') ? htmlPath.replace(/_trade_dashboard\.html$/, '.html') : null;
    const sourceJsonPath = fileName.endsWith('_trade_dashboard.html') ? htmlPath.replace(/_trade_dashboard\.html$/, '.json') : null;
    dashboards.push({
      id: `dashboard:${relativePath}`, kind, label: identity.label, folder, fileName, relativePath,
      strategy: identity.strategy, periodStart: identity.periodStart, periodEnd: identity.periodEnd,
      htmlPath, relatedReportPath: await exists(relatedReportPath ?? '') ? relatedReportPath : null,
      sourceJsonPath: await exists(sourceJsonPath ?? '') ? sourceJsonPath : null,
      lastModified: await modifiedDate(htmlPath), size: await fileSize(htmlPath),
    });
  }
  return dashboards.sort((left, right) => (right.lastModified ?? '').localeCompare(left.lastModified ?? '')).slice(0, 80);
}

async function collectHtmlFiles(parent: string): Promise<string[]> {
  try {
    const entries = await readdir(parent, { withFileTypes: true });
    const nested = await Promise.all(entries.map((entry) => entry.isDirectory()
      ? collectHtmlFiles(join(parent, entry.name))
      : entry.name.toLowerCase().endsWith('.html') ? [join(parent, entry.name)] : []));
    return nested.flat();
  } catch { return []; }
}

function dashboardKind(name: string): BacktestDashboardScan['kind'] | null {
  if (name.endsWith('_trade_dashboard.html')) return 'trade-dashboard';
  if (name === 'dashboard.html' || name.endsWith('_dashboard.html')) return 'dashboard';
  if (name === 'index.html') return 'index';
  return null;
}

function dashboardIdentity(name: string) {
  const match = /^(?<strategy>.+)_(?<start>\d{4}-\d{2}-\d{2})_(?<end>\d{4}-\d{2}-\d{2})_trade_dashboard\.html$/.exec(name);
  if (match?.groups) return { label: `${match.groups.strategy} 回测交易图集`, strategy: match.groups.strategy, periodStart: match.groups.start, periodEnd: match.groups.end };
  return { label: name.replace(/\.html$/, ''), strategy: null, periodStart: null, periodEnd: null };
}

async function exists(path: string) { try { await access(path); return true; } catch { return false; } }
async function modifiedDate(path: string) { try { return (await stat(path)).mtime.toISOString(); } catch { return null; } }
async function fileSize(path: string) { try { return (await stat(path)).size; } catch { return 0; } }
