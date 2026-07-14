from __future__ import annotations


DEV_WINDOWS = (
    ("dev1_2024h1", "2024-01-01", "2024-08-31", "震荡修复"),
    ("dev2_2024h2_2025h1", "2024-09-01", "2025-04-30", "快速牛市与震荡"),
)

VALIDATION_WINDOWS = (
    ("holdout_2025h2", "2025-05-01", "2025-12-31", "探索期验证（非独立）"),
    ("audit_bull_2020", "2020-04-01", "2021-02-28", "牛市"),
    ("audit_bear_2021_2022", "2021-03-01", "2022-04-30", "熊市"),
    ("audit_bear_2022", "2022-05-01", "2022-10-31", "熊市与反弹"),
    ("audit_mixed_2023", "2023-01-01", "2023-12-31", "震荡偏弱"),
    ("audit_2026ytd", "2026-01-01", "2026-07-14", "近期样本"),
)

POST_SELECTION_WINDOWS = (
    ("postselect_2019", "2019-01-01", "2019-12-31", "反弹与震荡"),
)


def select_windows(
    stage: str,
    raw: str,
    *,
    include_postselection: bool = False,
) -> list[tuple[str, str, str, str]]:
    candidates = list(DEV_WINDOWS if stage == "dev" else VALIDATION_WINDOWS)
    if stage == "postselection":
        candidates = list(POST_SELECTION_WINDOWS)
    if stage == "all":
        candidates = [*DEV_WINDOWS, *VALIDATION_WINDOWS]
        if include_postselection:
            candidates.extend(POST_SELECTION_WINDOWS)
    selected = {item.strip() for item in raw.split(",") if item.strip()}
    return [window for window in candidates if not selected or window[0] in selected]
