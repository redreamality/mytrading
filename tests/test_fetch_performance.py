# ABOUTME: 数据获取性能测试（集成测试），验证单股/批量数据获取速度、CSV 读取性能和连接稳定性。
"""数据获取性能测试脚本"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import pytest


@pytest.mark.integration
def test_fetch_single_stock_speed():
    """测试单只股票数据获取速度"""
    from mytrading.market_data.kline_fetch import fetch_kline_mootdx

    codes = ["000001", "600000", "000002"]

    for code in codes:
        start_time = time.perf_counter()
        df = fetch_kline_mootdx(
            code=code,
            start="20200101",
            end="20241231",
            adjust="qfq",
        )
        elapsed = time.perf_counter() - start_time
        print(f"[mootdx] {code}: {len(df)} 行, 耗时 {elapsed:.3f}s")


@pytest.mark.integration
def test_fetch_batch_speed():
    """测试批量获取速度"""
    from mytrading.market_data.kline_fetch import fetch_kline_batch
    from mytrading.market_data.paths import MarketDataPaths
    from mytrading.market_data.provenance import ProvenanceStore

    # 测试 10 只股票
    codes = [
        "000001", "000002", "000004", "000005", "000006",
        "000007", "000008", "000009", "000010", "000011",
    ]

    paths = MarketDataPaths(Path("data"))
    prov = ProvenanceStore(paths.provenance_path)

    start_time = time.perf_counter()
    results, failed = fetch_kline_batch(
        codes=codes,
        start="2020-01-01",
        end="2024-12-31",
        adjust="qfq",
        paths=paths,
        prov=prov,
        force_update=True,
        incremental=False,
        workers=4,
        max_null_ratio=0.3,
        min_rows_threshold=1,
    )
    elapsed = time.perf_counter() - start_time

    ok_count = sum(1 for r in results if r.ok)
    print(f"\n[批量获取] {len(codes)} 只股票, 成功 {ok_count}, 耗时 {elapsed:.3f}s")
    print(f"平均每只: {elapsed / len(codes):.3f}s")

    for r in results:
        status = "OK" if r.ok else "FAIL"
        print(f"  {r.code}: {status}, source={r.source}")


@pytest.mark.integration
def test_csv_read_speed():
    """测试 CSV 读取速度对比"""
    from mytrading.market_data.kline_fetch import _csv_first_last_date
    from mytrading.market_data.paths import MarketDataPaths

    paths = MarketDataPaths(Path("data"))
    csv_path = paths.kline_day_path(code="000001", adjust="qfq")

    if not csv_path.exists():
        print(f"CSV 文件不存在: {csv_path}")
        return

    # 方法1: 快速读取首尾日期
    start_time = time.perf_counter()
    for _ in range(100):
        first, last = _csv_first_last_date(csv_path)
    fast_elapsed = time.perf_counter() - start_time

    # 方法2: 全量读取
    start_time = time.perf_counter()
    for _ in range(100):
        df = pd.read_csv(csv_path, encoding="utf-8-sig")
        first_full = df["date"].iloc[0]
        last_full = df["date"].iloc[-1]
    full_elapsed = time.perf_counter() - start_time

    print(f"\n[CSV 日期读取] 100 次循环:")
    print(f"  快速方法: {fast_elapsed:.3f}s (首: {first}, 尾: {last})")
    print(f"  全量读取: {full_elapsed:.3f}s (首: {first_full}, 尾: {last_full})")
    print(f"  加速比: {full_elapsed / fast_elapsed:.1f}x")


@pytest.mark.integration
def test_mootdx_connection():
    """测试 mootdx 连接稳定性"""
    from mytrading.market_data.kline_fetch import _mootdx_client

    print("\n[mootdx 连接测试]")

    start_time = time.perf_counter()
    client = _mootdx_client()
    connect_time = time.perf_counter() - start_time
    print(f"  首次连接: {connect_time:.3f}s")

    # 测试复用
    start_time = time.perf_counter()
    client2 = _mootdx_client()
    reuse_time = time.perf_counter() - start_time
    print(f"  复用连接: {reuse_time:.6f}s")
    print(f"  是否同一对象: {client is client2}")


@pytest.mark.integration
def test_proxy_env():
    """检查代理环境变量"""
    import os

    print("\n[代理环境变量检查]")
    proxy_vars = ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"]
    found_any = False
    for var in proxy_vars:
        val = os.environ.get(var)
        if val:
            print(f"  {var} = {val}")
            found_any = True
    if not found_any:
        print("  未设置代理环境变量")


@pytest.mark.integration
def test_batch_with_workers():
    """测试不同 worker 数量的批量获取速度"""
    from mytrading.market_data.kline_fetch import fetch_kline_batch
    from mytrading.market_data.paths import MarketDataPaths
    from mytrading.market_data.provenance import ProvenanceStore

    codes = [
        "000001", "000002", "000004", "000005", "000006",
        "000007", "000008", "000009", "000010", "000011",
        "000012", "000014", "000016", "000017", "000018",
        "000019", "000020", "000021", "000022", "000023",
    ]

    paths = MarketDataPaths(Path("data"))
    prov = ProvenanceStore(paths.provenance_path)

    print("\n  [关闭一致性校验 verify_consistency=False]")
    for num_workers in [1, 4, 8]:
        start_time = time.perf_counter()
        results, failed = fetch_kline_batch(
            codes=codes,
            start="2024-01-01",
            end="2024-12-31",
            adjust="qfq",
            paths=paths,
            prov=prov,
            force_update=True,
            incremental=False,
            workers=num_workers,
            max_null_ratio=0.3,
            min_rows_threshold=1,
            verify_consistency=False,
        )
        elapsed = time.perf_counter() - start_time
        ok_count = sum(1 for r in results if r.ok)
        print(f"    workers={num_workers}: {ok_count}/{len(codes)} 成功, 耗时 {elapsed:.2f}s, 平均 {elapsed/len(codes):.3f}s/只")

        # 显示失败原因
        if failed:
            print(f"      失败: {failed}")
            for r in results:
                if not r.ok:
                    print(f"        {r.code}: {r.reason}")


@pytest.mark.integration
def test_akshare_speed():
    """测试 akshare 数据源速度"""
    from mytrading.market_data.kline_fetch import fetch_kline_akshare, fetch_kline_mootdx

    code = "000001"
    print("\n[mootdx vs akshare 速度对比]")

    # mootdx
    start = time.perf_counter()
    df_mootdx = fetch_kline_mootdx(code=code, start="20240101", end="20241231", adjust="qfq")
    t_mootdx = time.perf_counter() - start
    print(f"  mootdx: {t_mootdx:.3f}s ({len(df_mootdx)} 行)")

    # akshare
    try:
        start = time.perf_counter()
        df_akshare = fetch_kline_akshare(code=code, start="20240101", end="20241231", adjust="qfq")
        t_akshare = time.perf_counter() - start
        print(f"  akshare: {t_akshare:.3f}s ({len(df_akshare)} 行)")
        print(f"  akshare/mootdx 比值: {t_akshare/t_mootdx:.1f}x")
    except Exception as e:
        print(f"  akshare: 请求失败 - {type(e).__name__}: {e}")


@pytest.mark.integration
def test_fetch_one_detailed():
    """详细测试 fetch_one_kline 各阶段耗时"""
    from mytrading.market_data.kline_fetch import (
        fetch_one_kline,
        fetch_kline_mootdx,
        _write_kline_csv,
    )
    from mytrading.market_data.paths import MarketDataPaths
    from mytrading.market_data.provenance import ProvenanceStore

    code = "000001"
    paths = MarketDataPaths(Path("data"))
    prov = ProvenanceStore(paths.provenance_path)

    print("\n[fetch_one_kline 详细耗时分析]")

    # 1. 纯 mootdx 抓取
    start = time.perf_counter()
    df = fetch_kline_mootdx(code=code, start="20240101", end="20241231", adjust="qfq")
    t_mootdx = time.perf_counter() - start
    print(f"  1. fetch_kline_mootdx: {t_mootdx:.3f}s ({len(df)} 行)")

    # 2. 写入 CSV
    out_path = paths.kline_day_path(code=code, adjust="qfq")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    _write_kline_csv(out_path, df)
    t_write = time.perf_counter() - start
    print(f"  2. _write_kline_csv: {t_write:.3f}s")

    # 3. provenance 记录
    start = time.perf_counter()
    prov.record(f"test/{code}", {"test": True})
    t_prov = time.perf_counter() - start
    print(f"  3. provenance.record: {t_prov:.3f}s")

    # 4. 完整 fetch_one_kline
    start = time.perf_counter()
    result = fetch_one_kline(
        code=code,
        start="2024-01-01",
        end="2024-12-31",
        adjust="qfq",
        paths=paths,
        prov=prov,
        force_update=True,
        incremental=False,
        max_null_ratio=0.3,
        min_rows_threshold=1,
        verify_consistency=False,
    )
    t_full = time.perf_counter() - start
    print(f"  4. fetch_one_kline (完整): {t_full:.3f}s, source={result.source}")

    print(f"\n  开销分析: mootdx={t_mootdx:.3f}s + write={t_write:.3f}s + prov={t_prov:.3f}s = {t_mootdx+t_write+t_prov:.3f}s")
    print(f"  实际 fetch_one_kline: {t_full:.3f}s")
    print(f"  额外开销: {t_full - t_mootdx - t_write - t_prov:.3f}s")


if __name__ == "__main__":
    print("=" * 60)
    print("数据获取性能测试")
    print("=" * 60)

    test_proxy_env()
    test_mootdx_connection()
    test_fetch_single_stock_speed()
    test_csv_read_speed()
    test_akshare_speed()
    test_fetch_one_detailed()

    print("\n[批量获取测试 - 20只股票]")
    test_batch_with_workers()
