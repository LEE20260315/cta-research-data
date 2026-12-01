# -*- coding: utf-8 -*-
"""数据质量测试套件（schema 契约守门）。

规则实现全部在 tests/conftest.py（与 pipeline/run_checks.py 共用同一套，
避免两处维护）；本文件只负责把规则组织成可参数化的 pytest 测试。

设计原则
--------
- 期望列序从 conftest.CONTRACT **硬编码契约**读取（与 docs/schema_contract.md
  一字不差），绝不从数据动态推断——契约被破坏时测试必须保持"不认识坏数据"
  的立场，否则失去守门意义。
- 所有断言失败信息带 文件 + 行号/日期 + 数值，不允许只抛裸 assert。

抽样运行（其他子代理并行重写数据期间的 smoke test 用）::

    DQ_SUBDIRS=futures/continuous,futures/weekly pytest tests/test_data_quality.py

全量校验在数据重写完成后由审核人统一执行：
``python pipeline/run_checks.py``（同一套规则，含完整报告落盘）。
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))  # 保证可直接 import conftest
import conftest as dq  # noqa: E402

MAX_DETAIL = 20  # 单条断言信息最多展开的违规条数（防刷屏；完整明细走 run_checks 报告）


def _fmt(problems: list) -> str:
    lines = [f"  - [{p.rule}] {p.file}: {p.detail}" for p in problems[:MAX_DETAIL]]
    if len(problems) > MAX_DETAIL:
        lines.append(f"  - ...另有 {len(problems) - MAX_DETAIL} 条未展开"
                     f"（完整明细见 python pipeline/run_checks.py 报告）")
    return "\n".join(lines)


def _skip_if_sampled(subdir: str, selected_dirs: list) -> None:
    """DQ_SUBDIRS 抽样模式下，未选中的目录显式 SKIP（而不是静默漏测）。"""
    if subdir not in selected_dirs:
        pytest.skip(f"DQ_SUBDIRS 抽样模式，本次未选中 {subdir}")


# ---------------------------------------------------------------------------
# 1) schema 契约：每目录每文件列名+顺序精确等于契约
#    为什么测：下游按列名/位置取数，列序漂移会静默串列；期货缺 settle
#    则结算价类策略无法核算；股票缺任一契约列说明重写管线漏字段。
#    因此用 exact 等值比较：缺 settle / 缺列 / 多列 / 乱序全部 FAIL。
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("subdir", sorted(dq.CONTRACT))
def test_schema_contract_exact_order(subdir, data_root, selected_dirs):
    _skip_if_sampled(subdir, selected_dirs)
    expected = dq.CONTRACT[subdir]
    files = dq.list_parquet_files(data_root, subdir)
    assert files, (
        f"[{subdir}] 契约目录不存在或没有任何 parquet 文件: {data_root / subdir}\n"
        f"  （契约要求该目录存在，且全部文件列序 = {expected}）"
    )
    problems: list[dq.Violation] = []
    for f in files:
        actual = dq.read_schema_names(f)  # 只读元数据，不加载全表
        problems += dq.check_schema(f.relative_to(data_root).as_posix(), actual, expected)
    assert not problems, (
        f"[{subdir}] schema 契约违规：{len(problems)} 条（列序/缺列/多列）\n{_fmt(problems)}"
    )


# ---------------------------------------------------------------------------
# 2) date 质量：升序、无重复、无 NA、dtype 为 datetime64
#    为什么测：date 是面板对齐与回测切片的主键——dtype 不对则 merge/resample
#    行为不可预期；乱序影响切片与 diff 类因子；重复破坏面板唯一性；
#    NA 污染合并键。违规均带 行号+日期，可定位。
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("subdir", sorted(dq.CONTRACT))
def test_date_column_quality(subdir, data_root, selected_dirs):
    _skip_if_sampled(subdir, selected_dirs)
    files = dq.list_parquet_files(data_root, subdir)
    assert files, f"[{subdir}] 契约目录不存在或没有任何 parquet 文件: {data_root / subdir}"
    problems: list[dq.Violation] = []
    for f in files:
        rel = f.relative_to(data_root).as_posix()
        try:
            dates = dq.read_date_column(f)  # 只读 date 列
        except Exception as e:
            problems.append(dq.Violation(rel, "read.error",
                                         f"读取 date 列失败: {type(e).__name__}: {e}"))
            continue
        problems += dq.check_date_quality(rel, dates)
    assert not problems, f"[{subdir}] date 质量违规 {len(problems)} 条:\n{_fmt(problems)}"


# ---------------------------------------------------------------------------
# 3) 价格合理性：close>0；high>=low；high>=max(open,close)；
#    low<=min(open,close)；volume>=0；close/volume/ohlc 为 NaN 也 FAIL。
#    为什么测：价格直接进入信号与盈亏计算——close<=0 或 NaN 会让收益率
#    出现 inf/NaN 并静默传播；OHLC 自洽是行情数据最基本的合理性；
#    volume<0/NaN 使量能不可用。违反任何一条即 FAIL 并打印 行号+日期+数值。
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("subdir", sorted(dq.CONTRACT))
def test_price_sanity(subdir, data_root, selected_dirs, price_exceptions):
    _skip_if_sampled(subdir, selected_dirs)
    files = dq.list_parquet_files(data_root, subdir)
    assert files, f"[{subdir}] 契约目录不存在或没有任何 parquet 文件: {data_root / subdir}"
    problems: list[dq.Violation] = []
    for f in files:
        rel = f.relative_to(data_root).as_posix()
        try:
            df = dq.read_price_frame(f)
        except Exception as e:
            problems.append(dq.Violation(
                rel, "read.error",
                f"读取价格列 {dq.PRICE_CHECK_COLUMNS} 失败（常见原因: schema 违反契约）: "
                f"{type(e).__name__}: {e}"))
            continue
        problems += dq.check_price_sanity(rel, df)
    # 契约 v1.2：经独立源复核仍存在并已登记台账的价格违规 → EXCEPTED（不判 FAIL）
    real, excepted = dq.split_excepted(problems, price_exceptions)
    for v in excepted:
        print(f"[EXCEPTED] [{v.rule}] {v.file}: {v.detail}")
    if excepted:
        print(f"[{subdir}] 价格例外（已登记台账，不判 FAIL）: {len(excepted)} 条")
    assert not real, f"[{subdir}] 价格合理性违规 {len(real)} 条:\n{_fmt(real)}"


# ---------------------------------------------------------------------------
# 4) 跨品种日历对齐（WARN 级，不判 FAIL）
#    为什么测：跨品种对齐是组合回测的前提。抽 futures/continuous 里实际
#    存在的流动性品种（AG/AL/RB/CU/M/TA），比较各自最新 250 个交易日的
#    日期集合；与联合交易日历差异 >3 天说明某品种数据滞后或日历错位。
#    这是质量信号而非硬性错误 → 仅 WARN（打印差异样本），测试恒 PASS。
# ---------------------------------------------------------------------------
def test_calendar_alignment_continuous_warn_only(data_root, selected_dirs):
    if "futures/continuous" not in selected_dirs:
        pytest.skip("DQ_SUBDIRS 抽样模式，本次未选中 futures/continuous")
    latest = dq.collect_liquid_symbol_dates(data_root)
    if len(latest) < 2:
        pytest.skip(f"futures/continuous 中可用的流动性品种不足 2 个"
                    f"（找到 {sorted(latest)}），无法做对齐检查")
    for sym, idx in sorted(latest.items()):
        print(f"[INFO] {sym}: 窗口 {dq.fmt_date(idx.min())} ~ {dq.fmt_date(idx.max())}，"
              f"{len(idx)} 个交易日")
    msgs = dq.check_calendar_alignment(latest)
    for m in msgs:
        print(m)
        warnings.warn(m, category=UserWarning)  # 让 pytest 的 warnings summary 直接可见
    # WARN 级：无论 msgs 是否为空，本测试恒 PASS，不判 FAIL。
    print(f"[INFO] 日历对齐检查完成：覆盖品种 {sorted(latest)}，"
          f"窗口=最新 {dq.CALENDAR_WINDOW} 个交易日，WARN {len(msgs)} 条")
