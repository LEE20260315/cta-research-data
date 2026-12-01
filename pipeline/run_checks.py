# -*- coding: utf-8 -*-
"""数据质量校验单一入口（对 parquet 只读，绝不写库）。

用法::

    python pipeline/run_checks.py                          # 默认校验全部契约目录
    python pipeline/run_checks.py --dir futures/continuous # 只校验指定目录
    python pipeline/run_checks.py --dir futures/weekly --dir equity/daily

规则实现与 tests/ 共用同一套（tests/conftest.py，经 importlib 直接加载），
此处只做编排、统计与报告，避免 CLI 与测试两处维护校验逻辑。

退出码: 0=无 FAIL（WARN 允许）；1=存在 FAIL；2=用法错误。详见 pipeline/README.md。
"""
from __future__ import annotations

import argparse
import importlib.util
import platform
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import pyarrow

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = PROJECT_ROOT / "tests"
REPORTS_DIR = PROJECT_ROOT / "reports"

STDOUT_DETAIL_LIMIT = 30  # stdout 每目录最多展开的违规条数（完整明细一律写入报告文件）


def _load_rules():
    """直接加载 tests/conftest.py —— 与 pytest 测试共用同一份规则代码。"""
    path = TESTS_DIR / "conftest.py"
    spec = importlib.util.spec_from_file_location("dq_rules", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载规则模块: {path}")
    mod = importlib.util.module_from_spec(spec)
    # 必须先注册进 sys.modules 再 exec：Python 3.14 的 @dataclass 处理时
    # 会查 sys.modules[cls.__module__]，不注册会 AttributeError(NoneType)
    sys.modules["dq_rules"] = mod
    spec.loader.exec_module(mod)
    return mod


dq = _load_rules()


def check_directory(data_root: Path, subdir: str, exceptions: dict | None = None) -> dict:
    """对一个契约目录执行全部规则（schema / date / 价格），返回统计与全量违规。

    exceptions（契约 v1.2）：价格例外台账 {(file,rule): {date,...}}；
    命中台账的价格违规归入 n_excepted（不判 FAIL），其余才计入失败。
    """
    exceptions = exceptions or {}
    res = {
        "subdir": subdir,
        "n_files": 0,
        "n_pass_files": 0,
        "n_excepted_problems": 0,  # 已豁免的违规条数（不计 FAIL，仍打印）
        "dir_missing": False,  # 目录不存在或没有任何 parquet 文件（契约违规，FAIL）
        "schema_fail_files": 0,
        "date_fail_files": 0,
        "price_fail_files": 0,
        "problems": [],  # list[dq.Violation]，全量（报告文件不截断）
    }
    files = dq.list_parquet_files(data_root, subdir)
    res["n_files"] = len(files)
    if not files:
        res["dir_missing"] = True
        res["problems"].append(dq.Violation(
            subdir + "/", "dir.missing",
            f"目录不存在或没有任何 parquet 文件: {data_root / subdir}"))
        return res

    for f in files:
        rel = f.relative_to(data_root).as_posix()
        failed = False

        # (1) schema 契约：只读 parquet 元数据，开销极小
        sch = dq.check_schema(rel, dq.read_schema_names(f), dq.CONTRACT[subdir])
        if sch:
            res["schema_fail_files"] += 1
            res["problems"].extend(sch)
            failed = True

        # (2)(3) date 质量 + 价格合理性：一次读取所需列（date 与 OHLCV 一并读）
        try:
            df = dq.read_price_frame(f)
        except Exception as e:
            # 读取失败通常是 schema 违反契约的连锁反应（如缺 date 列）
            res["price_fail_files"] += 1
            res["problems"].append(dq.Violation(
                rel, "read.error",
                f"读取列 {dq.PRICE_CHECK_COLUMNS} 失败（常见原因: schema 不符合契约）: "
                f"{type(e).__name__}: {e}"))
            continue

        dpr = dq.check_date_quality(rel, df["date"])
        ppr = dq.check_price_sanity(rel, df)
        # 契约 v1.2：价格违规按例外台账行级豁免；部分命中仍算真实违规（诚实优先）
        ppr_real, ppr_excepted = dq.split_excepted(ppr, exceptions)
        res["n_excepted_problems"] += len(ppr_excepted)
        res["problems"].extend(ppr_excepted)
        if dpr:
            res["date_fail_files"] += 1
            res["problems"].extend(dpr)
            failed = True
        if ppr_real:
            res["price_fail_files"] += 1
            res["problems"].extend(ppr_real)
            failed = True
        if not failed:
            res["n_pass_files"] += 1
    return res


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python pipeline/run_checks.py",
        description="数据质量校验单一入口（对 parquet 只读，绝不写库）。",
        epilog=("退出码: 0=无 FAIL(允许 WARN) | 1=存在 FAIL | 2=用法错误\n"
                "规则与 tests/test_data_quality.py 共用同一实现(tests/conftest.py)"),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--dir", action="append", default=None, metavar="SUBDIR",
                        help="要校验的目录（相对数据根目录），可重复传入；缺省=全部契约目录")
    parser.add_argument("--data-root", default=None, metavar="PATH",
                        help="覆盖数据根目录（缺省=项目根目录）")
    args = parser.parse_args(argv)

    data_root = Path(args.data_root).resolve() if args.data_root else dq.DATA_ROOT

    # 契约 v1.2：加载价格例外台账（无台账 = 空，行为不变）
    exceptions = dq.load_price_exceptions(data_root)
    if exceptions:
        print(f"[INFO] 已加载价格例外台账: {len(exceptions)} 个 (file,rule) 组合"
              f"（reports/price_exceptions_*.csv，命中条目降级 EXCEPTED 不计 FAIL）")

    dirs = args.dir if args.dir else sorted(dq.CONTRACT)
    dirs = list(dict.fromkeys(dirs))  # 去重保序
    unknown = [d for d in dirs if d not in dq.CONTRACT]
    if unknown:
        print(f"[用法错误] 未登记目录: {unknown}；契约目录仅有 {sorted(dq.CONTRACT)}")
        return 2

    now = datetime.now()
    ts = now.strftime("%Y%m%d_%H%M%S")
    report_path = REPORTS_DIR / f"validation_{ts}.txt"
    if report_path.exists():
        # 同一秒内连续运行时避免覆盖上一份报告
        report_path = REPORTS_DIR / f"validation_{ts}_{now.strftime('%f')}.txt"

    report_lines: list[str] = []

    def emit(line: str = "") -> None:
        """同时输出到 stdout 与报告缓冲。"""
        print(line)
        report_lines.append(line)

    emit("=" * 72)
    emit("数据质量校验报告")
    emit(f"时间: {now.strftime('%Y-%m-%d %H:%M:%S')}")
    emit(f"数据根目录: {data_root}")
    emit(f"校验目录: {dirs}")
    emit(f"环境: Python {platform.python_version()} | "
         f"pandas {pd.__version__} | pyarrow {pyarrow.__version__}")
    emit("规则: schema 契约(列序硬编码) / date 质量 / 价格合理性 / 跨品种日历对齐(WARN)")
    emit("注意: 本工具对 parquet 只读，绝不写库。")
    emit("=" * 72)

    any_fail = False
    total_files = 0
    total_pass = 0
    total_excepted = 0  # 已豁免违规总条数（EXCEPTED，不计 FAIL）

    for subdir in dirs:
        r = check_directory(data_root, subdir, exceptions)
        total_files += r["n_files"]
        total_pass += r["n_pass_files"]
        total_excepted += r["n_excepted_problems"]
        n_fail_files = r["n_files"] - r["n_pass_files"]
        dir_fail = (n_fail_files > 0) or r["dir_missing"]
        any_fail = any_fail or dir_fail

        emit("")
        tag = "FAIL(目录缺失/空)" if r["dir_missing"] else ("FAIL" if dir_fail else "PASS")
        excepted_note = (f" | EXCEPTED {r['n_excepted_problems']} 条"
                         if r["n_excepted_problems"] else "")
        emit(f"[{subdir}] 文件 {r['n_files']} | "
             f"通过 {r['n_pass_files']} / 失败 {n_fail_files} | {tag}{excepted_note}")
        if r["dir_missing"]:
            for p in r["problems"]:
                emit(f"    - [{p.rule}] {p.file}: {p.detail}")
        elif dir_fail:
            emit(f"  - schema 契约 : {r['schema_fail_files']} 个文件违规")
            emit(f"  - date 质量   : {r['date_fail_files']} 个文件违规")
            emit(f"  - 价格合理性  : {r['price_fail_files']} 个文件违规")
            probs = r["problems"]
            emit(f"  失败明细（共 {len(probs)} 条；stdout 最多展开 "
                 f"{STDOUT_DETAIL_LIMIT} 条，完整明细见报告文件）:")
            for i, p in enumerate(probs):
                line = f"    - [{p.rule}] {p.file}: {p.detail}"
                report_lines.append(line)  # 报告文件永远全量
                if i < STDOUT_DETAIL_LIMIT:
                    print(line)
            if len(probs) > STDOUT_DETAIL_LIMIT:
                print(f"    - ...另有 {len(probs) - STDOUT_DETAIL_LIMIT} 条仅写入报告文件")

    # WARN 级：跨品种日历对齐（仅当本次校验包含 futures/continuous）
    warn_msgs: list[str] = []
    if "futures/continuous" in dirs:
        emit("")
        latest = dq.collect_liquid_symbol_dates(data_root)
        if len(latest) >= 2:
            emit(f"[WARN 级检查] 日历对齐: futures/continuous 流动性品种 "
                 f"{sorted(latest)}，最新 {dq.CALENDAR_WINDOW} 个交易日:")
            for sym in sorted(latest):
                idx = latest[sym]
                emit(f"  {sym}: {dq.fmt_date(idx.min())} ~ "
                     f"{dq.fmt_date(idx.max())} ({len(idx)} 个交易日)")
            warn_msgs = dq.check_calendar_alignment(latest)
            if warn_msgs:
                for m in warn_msgs:
                    emit("  " + m)
            else:
                emit("  [PASS] 所有品种与联合交易日历差异均 <= 3 天")
        else:
            emit(f"[WARN 级检查] 日历对齐: 可用流动性品种不足 2 个"
                 f"（找到 {sorted(latest)}），跳过")

    emit("")
    emit("=" * 72)
    emit(f"总体: 目录 {len(dirs)} | 文件 {total_files} | 通过 {total_pass} | "
         f"失败 {total_files - total_pass} | EXCEPTED {total_excepted} 条 | "
         f"WARN {len(warn_msgs)}")
    if any_fail:
        emit("结论: FAIL —— 存在必须修复的违规（EXCEPTED 不计入）。退出码 1。完整明细见报告文件。")
    else:
        emit("结论: PASS" + ("（含 WARN/EXCEPTED，仅提示不阻断）" if (warn_msgs or total_excepted) else "") +
             "。退出码 0。完整明细见报告文件。")
    emit("=" * 72)

    # 报告落盘（utf-8）
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(f"报告已写入: {report_path}")

    return 1 if any_fail else 0


if __name__ == "__main__":
    sys.exit(main())
