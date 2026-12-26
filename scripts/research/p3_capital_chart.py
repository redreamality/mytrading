from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path("artifacts/research")
POLICIES = {"base": "无门控基线", "half": "每席 10%", "pause": "弱市暂停新仓",
            "flatten": "弱市暂停并清仓", "pause_low_vol20": "暂停 + 低波排序",
            "pause_peer": "暂停 + 无信号对照"}
plt.rcParams.update({"font.family": ["Microsoft YaHei", "Noto Sans CJK SC"] if not
                     Path("C:/Windows/Fonts/msyh.ttc").exists() else ["Microsoft YaHei"],
                     "axes.unicode_minus": False})
fig, axes = plt.subplots(1, 2, figsize=(11, 5.4))
fig.subplots_adjust(left=.19, right=.97, bottom=.14, top=.76, wspace=.18)
fig.text(.035, .91, "弱市暂停开仓降低了回撤，收益改善没有跨时期延续", size=16, weight="bold")
fig.text(.035, .84, "●  主窗口  2022 至 2026-12-15（25 个账户窗口）", color="#006f73")
fig.text(.51, .84, "●  早期复核  2020 至 2021（4 个账户窗口）", color="#a34c11")
for i, ax in enumerate(axes):
    ax.set_title(["平均收益（%）", "平均最大回撤（%）"][i], fontsize=11)
    ax.set_xlim([(-30, 11), (0, 46)][i])
    ax.spines[:].set_visible(False)
    ax.set_yticks(range(6), labels=list(POLICIES.values()) if i == 0 else [""] * 6)
    ax.set_ylim(5.6, -.6)
    ax.tick_params(length=0, labelsize=10)
    ax.axvline(0, color="#aab2ba", lw=.9)
    ax.grid(axis="x", color="#e3e8ec", lw=.7)
    for folder, color, off in [("p3_capital", "#006f73", -.16), ("p3_earlier", "#a34c11", .16)]:
        df = pd.read_csv(ROOT / folder / "runs.csv")
        values = df[df.cost == 1].groupby("mode")[["ret", "drawdown"][i]].mean().loc[list(POLICIES)] * 100
        y = np.arange(6) + off
        ax.barh(y, values, height=.22, color=color, zorder=2)
        for j, val in zip(y, values):
            ax.text(val + (.6 if val >= 0 else -.6), j, f"{val:.2f}", va="center",
                    ha="left" if val >= 0 else "right", size=9, color=color)
fig.text(.035, .035, "独立账户按年重置，每组 400 只。含普通成本，期末按市值估值。两期股票池不同。", size=9)
fig.savefig(ROOT / "p3_capital/comparison.png", dpi=140)
