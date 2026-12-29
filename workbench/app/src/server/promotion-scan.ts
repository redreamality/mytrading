import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { PaperAccount } from '../contracts/evidence';
import type { Promotion } from '../contracts/promotion';
import { artifact, names, row, stringOf, stringsOf, type JsonRow } from './artifact-reader.ts';
import { sha } from './ledger-trail.ts';
import { assess, reviewHistory } from './promotion-gates.ts';

const directory = 'artifacts/strategy-promotion';
const text = (root: string, file: string) => readFile(join(root, file), 'utf8').catch(() => '');

async function registry(root: string) {
  const base = 'src/mytrading/strategies';
  const index = await text(root, `${base}/__init__.py`);
  const result = new Map<string, string>();
  for (const [,module] of index.matchAll(/^from mytrading\.strategies\.(\w+) import /gm)) {
    const source = (await text(root, `${base}/${module}.py`)).replaceAll('\r\n', '\n');
    for (const [,id] of source.matchAll(/^@register\(["']([\w-]+)["']\)/gm)) result.set(id, sha(source));
  }
  return result;
}

function candidate(id: string, config: JsonRow | null, code: string | undefined, source: string): Promotion {
  return { strategy: id, configured: config?.enabled === true ? '已开启' : config?.enabled === false ? '已关闭' : '未知',
    registered: !!code, version: code ?? '', params: config ? sha(JSON.stringify(config.params ?? {})) : '',
    match: false, stage: '研究假设', status: '历史证据待补', source, digest: '', account: null,
    issues: [], history: [], hypothesis: '', rules: '', snapshot: '', run: '', report: '', windows: [] };
}

function disposition(p: Promotion) {
  const latest = p.history.at(-1)?.decision;
  const active = p.configured === '已开启' && p.match;
  if (latest === '暂停' || latest === '回退' || latest === '驳回') return active ? `待暂停 · ${latest}后配置仍开启` : latest;
  if (latest === '批准' && p.stage === '待审') return active && p.registered ? '已启用' : '已批准未启用';
  if (active) return '待暂停 · 已开启但缺有效批准或验证';
  return p.issues.length ? '暂缓晋级' : '待 owner 审批';
}

export async function scanPromotions(root: string, accounts: PaperAccount[]) {
  const config = await artifact(root, 'configs/strategies.json') ?? {};
  const registered = await registry(root);
  const policy = await artifact(root, 'configs/strategy-promotion.json');
  const owners = stringsOf(policy?.owners);
  const results: Promotion[] = [];
  const current = new Set([...Object.keys(config), ...registered.keys()]);
  const reports = await names(root, 'artifacts/backtest');
  for (const file of await names(root, directory)) {
    if (!/^[\w.-]+\.evidence\.json$/.test(file)) continue;
    const source = `${directory}/${file}`;
    const raw = await text(root, source);
    let input: JsonRow | null = null;
    try { input = row(JSON.parse(raw)); } catch { /* 保留不可读清单的位置。 */ }
    const id = stringOf(input?.strategy);
    const p = candidate(id ?? file, row(config[id ?? '']), registered.get(id ?? ''), source);
    results.push(p);
    if (!input || !id) { p.issues.push('清单不可读或策略缺失'); continue; }
    const value = (key: string) => stringOf(input?.[key]) ?? '';
    p.match = !!p.version && !!p.params && p.version === input.version && p.params === input.params;
    if (p.match) current.delete(id);
    p.digest = sha(raw);
    p.version = value('version'); p.params = value('params'); p.hypothesis = value('hypothesis');
    p.rules = stringOf(row(input.rules)?.version) ?? ''; p.snapshot = value('snapshot'); p.run = value('run');
    p.report = value('report'); p.account = stringOf(input.account);
    const report = reports.includes(p.report) && p.report.endsWith('.json') ? await text(root, `artifacts/backtest/${p.report}`) : '';
    let result: JsonRow | null = null;
    try { result = row(JSON.parse(report)); } catch { /* 缺报告不能进入验证。 */ }
    if (!result || !Array.isArray(result.trades) || !result.trades.length || result.strategy !== id || sha(report) !== input.report_sha256 || row(result.metadata)?.research_signal_mode === true) {
      p.issues.push('回测报告缺失、摘要不符、策略不符或仅为信号研究');
    }
    if (!/^[a-f0-9]{64}$/.test(p.version) || !/^[a-f0-9]{64}$/.test(p.params)) p.issues.push('版本摘要无效');
    const binding = row(row(policy?.runs)?.[p.run]);
    if (!binding || !['strategy', 'version', 'params', 'snapshot', 'report_sha256', 'mode'].every(k => binding[k] === input?.[k])) {
      p.issues.push('运行版本、快照或回测摘要未独立核对');
    }
    const review = await artifact(root, source.replace(/\.evidence\.json$/, '.reviews.json'));
    const policyRules = row(row(policy?.rules)?.[p.rules]);
    if (!policyRules || !row(input.rules) || Object.keys(policyRules).length !== Object.keys(row(input.rules) ?? {}).length ||
        Object.entries(policyRules).some(([k,v]) => row(input.rules)?.[k] !== v)) p.issues.push('未匹配独立预设规则');
    p.history = reviewHistory(review?.history, p.digest, owners);
    const bound = binding?.first_plan === input.first_plan && binding?.account === p.account;
    const original = p.account;
    const folder = original?.replace(/\/\d{4}-\d{2}-\d{2}\.json$/, '');
    const latest = accounts.find(a => folder && a.source.startsWith(folder + '/') &&
      a.source.slice(0, a.source.lastIndexOf('/')) === folder);
    const observed = latest?.trail?.days.find(d => d.plan === input?.last_plan)?.date;
    if (latest && observed && original === folder + '/' + observed + '.json') p.account = latest.source;
    assess(p, input, bound && observed && original === folder + '/' + observed + '.json' ? accounts : []);
    if (observed && p.history.some(h => h.decision === '批准' && Date.parse(h.at) < Date.parse(observed))) p.history = [];
    if (review && !p.history.length) p.issues.push('审批人、时间或证据摘要待核');
    p.status = disposition(p);
  }
  for (const p of results) {
    if (p.match && results.some(other => other !== p && other.match && other.strategy === p.strategy)) {
      p.issues.push('当前版本有多份清单，需消除冲突');
      p.status = '版本冲突 · 待核';
    }
  }
  for (const id of current) {
    const item = candidate(id, row(config[id]), registered.get(id), 'configs/strategies.json');
    item.issues.push('缺当前版本的研究清单');
    results.push(item);
  }
  return results;
}
