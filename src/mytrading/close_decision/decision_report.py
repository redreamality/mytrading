from __future__ import annotations

from collections import defaultdict

from mytrading.close_decision.decision_bundle import DecisionBundle


def render_review_markdown(bundle: DecisionBundle) -> str:
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for action in bundle.actions:
        grouped[action.action].append(
            {
                "code": action.code,
                "strategy": action.strategy_alias,
                "reason": action.reason_lines[0] if action.reason_lines else "",
                "weight": "-" if action.target_weight is None else f"{action.target_weight:.1%}",
            }
        )

    lines = [
        f"# 日终决策复盘 {bundle.decision_date}",
        "",
        f"- 计划窗口：`{bundle.plan_for}`",
        f"- 上一状态：`{bundle.state_input_date or '初始空仓'}`",
        f"- 候选数量：{bundle.market_status['candidate_count']}",
        f"- 决策后持仓数：{bundle.market_status['position_count_after']}",
        "",
    ]
    for key, title in (("sell", "卖出建议"), ("hold", "继续持有"), ("buy", "买入建议"), ("skip", "跳过项目")):
        lines.append(f"## {title}")
        rows = grouped.get(key, [])
        if not rows:
            lines.append("- 无")
            lines.append("")
            continue
        for row in rows:
            lines.append(f"- `{row['code']}` {row['strategy']} | 目标仓位 {row['weight']} | {row['reason']}")
        lines.append("")
    if bundle.warnings:
        lines.append("## 警告")
        for warning in bundle.warnings:
            lines.append(f"- {warning}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"
