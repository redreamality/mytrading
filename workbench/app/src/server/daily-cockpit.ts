import { join } from 'node:path';
import type { DailyData, HealthState } from '../contracts/cockpit';
import type { RepositoryScan } from './repository';

export function buildDaily(scan: RepositoryScan): DailyData {
  const daily = scan.daily; const selection = daily.selection; const research = daily.research;
  const candidateCount = selection.strategies.reduce((sum, item) => sum + item.candidates, 0);
  const hasBlocked = selection.strategies.some((item) => item.state === 'blocked');
  const hasFailed = selection.strategies.some((item) => item.state === 'failed');
  const missingCandidateDetails = candidateCount > 0 && !selection.resultPath;
  const selectionState: HealthState = !selection.summaryPath ? 'unknown' : hasFailed || missingCandidateDetails ? 'warning' : hasBlocked && candidateCount === 0 ? 'blocked' : candidateCount ? 'passed' : 'warning';
  const researchState: HealthState = !research.path ? 'unknown' : research.conclusions.length ? 'passed' : 'warning';
  return {
    promotions: daily.promotions, targetDate: daily.targetDate,
    run: daily.run, accounts: daily.accounts, documents: daily.documents, evidence: daily.evidence,
    state: daily.run.status === 'failed' || daily.run.completion?.task === false ? 'warning' : overallState(selectionState, researchState),
    selection: { state: selectionState, date: selection.date, totalStocks: selection.totalStocks, candidates: candidateCount, strategies: selection.strategies, picks: selection.picks, summaryPath: selection.summaryPath, resultPath: selection.resultPath },
    research: { state: researchState, date: research.date, path: research.path, title: research.title, conclusions: research.conclusions, uncertainties: research.uncertainties },
    schedule: {
      label: 'Daily Run', cadence: '工作日收盘后', sourcePath: join(scan.root, '.github', 'workflows', 'daily-run.yml'),
      steps: [
        { id: 'sync', label: '同步行情与质量门' }, { id: 'selection', label: '运行每日选股' },
        { id: 'research', label: '整理研究结论' }, { id: 'decision', label: '生成日终决策' },
        { id: 'index-research', label: '按日期触发指数研究' },
      ],
    },
  };
}

function overallState(selection: HealthState, research: HealthState): HealthState {
  if (selection === 'blocked') return 'blocked';
  if (selection === 'unknown' && research === 'unknown') return 'unknown';
  if (selection === 'warning' || research === 'warning' || research === 'unknown') return 'warning';
  return 'passed';
}
