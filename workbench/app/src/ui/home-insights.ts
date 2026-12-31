import type { OverviewData } from '../contracts/cockpit';
import type { ActiveMarketValue, HomeHolding } from '../contracts/home';
import type { Promotion } from '../contracts/promotion';

export function marketChange({ value, previous }: ActiveMarketValue) {
  if (value == null || !previous || previous.close <= 0) return '缺少有效前收，暂不能比较';
  const change = value / previous.close - 1;
  if (!change) return '活跃市值与前收持平';
  const percent = Math.abs(change * 100);
  const amount = percent < 0.01 ? '不足 0.01%' : `${percent.toFixed(2)}%`;
  return `活跃市值较前收${change > 0 ? '增加' : '减少'} ${amount}`;
}

export function marketRisk(data: ActiveMarketValue, { market, selection }: OverviewData) {
  const date = selection.asOf;
  const aligned = data.state === 'valid' && date && date === data.dataAsOf &&
    (!market.sourceDate || market.sourceDate === date);
  const regime = data.regime ?? (aligned ? market.regime : null);
  const label = regime === 'bear' ? '红层偏空' : regime === 'bull' ? '红层偏多' : '红层待核';
  if (aligned && market.allowed === false) return `${label}，阻断新开仓，已有持仓单独判断。`;
  if (aligned && market.allowed === true) return `${label}，该批选股允许新开仓，仍需核对个股信号。`;
  if (regime === 'bear') return '红层偏空，新开仓风险较高；持仓退出另看个股规则。';
  if (regime === 'bull') return '红层偏多，仍需核对开仓限制和个股信号。';
  return '红层待核，不能仅凭单日涨跌判断能否新开仓。';
}

export function holdingAction(item: HomeHolding) {
  if (item.quoteState === 'stale') return '报价过期';
  if (item.quoteState !== 'live' || !item.quoteAt || !item.quote || item.quote <= 0 || !item.reason.trim()) return '待核';
  return item.action === '卖一半' ? '卖半' : item.action ?? '待核';
}

export function promotionSummary(items: Promotion[]) {
  if (!items.length) return '暂无可核对的策略版本';
  const counts = new Map<string, number>();
  for (const item of items) {
    const status = item.status.startsWith('待暂停') ? '待暂停' :
      item.status === '待 owner 审批' ? '待审批' : item.status;
    counts.set(status, (counts.get(status) ?? 0) + 1);
  }
  const priority = ['待暂停', '版本冲突 · 待核', '待审批', '已批准未启用', '已启用'];
  const statuses = [...new Set([...priority, ...counts.keys()])].filter(status => counts.has(status));
  return statuses.slice(0, 3).map(status => `${counts.get(status)} 个版本${status}`).join(' · ');
}
