from __future__ import annotations

from datetime import date

import pandas as pd

from rq2.pipeline import RQ2Config


def build_industry_profile(cfg: RQ2Config) -> None:
    from rq2.industry_alpha import build_industry_alpha_profile

    samples_path = cfg.output_dir / "2026-05-28" / "signal_validation_samples.csv"
    if not samples_path.exists():
        raise FileNotFoundError(
            f"先跑 validate-signal 生成 {samples_path}，再 build-industry-profile"
        )
    samples = pd.read_csv(samples_path, encoding="utf-8-sig",
                           dtype={"stock_code": str})
    profile = build_industry_alpha_profile(samples, cfg.cache_dir)
    print(f"[rq2] industry_alpha_profile: {len(profile)} industries")
    print(profile.to_string(index=False))


def run_walkforward(cfg: RQ2Config) -> None:
    from rq2.walkforward import render_walkforward_md, run_walkforward_validation

    samples_path = cfg.output_dir / "2026-05-28" / "signal_validation_samples.csv"
    if not samples_path.exists():
        raise FileNotFoundError(
            f"先跑 validate-signal 生成 {samples_path}，再 walkforward-validate"
        )
    samples = pd.read_csv(samples_path, encoding="utf-8-sig",
                           dtype={"stock_code": str})
    replay, summary = run_walkforward_validation(samples, cfg.cache_dir,
                                                  sector_cache_dir=cfg.cache_dir)
    out_dir = cfg.output_dir / date.today().strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "walkforward_validation.md"
    md_path.write_text(render_walkforward_md(replay, summary), encoding="utf-8")
    replay.to_csv(out_dir / "walkforward_replay.csv", index=False, encoding="utf-8-sig")
    print(f"[walkforward] N={len(replay)} -> {md_path}")
    print(summary.to_string(index=False))


def run_strict_walkforward(cfg: RQ2Config) -> None:
    from rq2.strict_walkforward import (
        render_strict_md,
        run_strict_walkforward as _runner,
    )

    samples_path = cfg.output_dir / "2026-05-28" / "signal_validation_samples.csv"
    if not samples_path.exists():
        raise FileNotFoundError(
            f"先跑 validate-signal 生成 {samples_path}，再 strict-walkforward"
        )
    samples = pd.read_csv(samples_path, encoding="utf-8-sig",
                           dtype={"stock_code": str})
    fin_cache = cfg.cache_dir / "financials_history"
    oos_df, summary = _runner(
        samples,
        financials_cache_dir=fin_cache,
        sector_cache_dir=cfg.cache_dir,
    )
    out_dir = cfg.output_dir / date.today().strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "strict_walkforward.md"
    md_path.write_text(render_strict_md(oos_df, summary), encoding="utf-8")
    oos_df.to_csv(out_dir / "strict_walkforward_oos.csv",
                   index=False, encoding="utf-8-sig")
    print(f"[strict-walkforward] OOS N={len(oos_df)} -> {md_path}")
    print(summary.to_string(index=False))
