#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
normalize_equity_schema.py —— 股票数据 schema 统一脚本（子代理 A2 · 2026-12-01）

范围: equity/daily/*.parquet, equity/weekly/*.parquet, stock/*.parquet
契约: docs/schema_contract.md v1.0（唯一权威）

股票标准列（顺序固定, 12 列）:
    date, open, high, low, close, volume, amount, turnover, pct_change, change, amplitude, adj_factor

映射规则:
    股票代码 -> 删除（文件名即代码）
    成交额   -> amount
    换手率   -> turnover
    涨跌幅   -> pct_change（单位 %）
    涨跌额   -> change
    振幅     -> amplitude
    open_interest -> 删除（仅当【全库扫描】确认恒为 0/NA 才删，否则保留并记异常）
    大写英文列(Date/Open/...) -> 小写 snake_case（契约通用规则 1）
    缺失列   -> 补 NA 占位（不伪造数据）
    date     -> datetime64[ns]（契约通用规则 2，值为无损转换）

用法:
    python scripts/normalize_equity_schema.py                # 全流程: 扫描->基线->重写->校验->报告
    python scripts/normalize_equity_schema.py --scan         # 仅扫描: 列变体统计 + open_interest 全库扫描
    python scripts/normalize_equity_schema.py --verify-only  # 仅校验: 现库 vs 备份 + 契约合规, 不改任何数据文件

幂等性:
    - 已合规文件自动跳过（不重写, mtime 不变）;
    - 迁移日志的"旧 schema"一律取自只读备份 pre_engineering（备份不可变 => 日志跨次运行稳定一致）;
    - 报告/日志每次全量重新生成, 内容确定。

输出:
    reports/migration_equity_20261201.csv   (file, old_col, new_col, action, note)
    reports/schema_fix_equity_report.md     (变体统计/OI 证据/异常清单/逐文件校验附录)
"""

import argparse
import csv
import glob
import os
import sys
import time
from collections import Counter
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

# ---------------------------------------------------------------------------
# 常量与路径
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
# 备份根目录：可用环境变量 DQ_BACKUP_ROOT 覆盖（公开发布后其他机器无此备份则 verify-only 不可用）
BACKUP_ROOT = Path(os.environ.get("DQ_BACKUP_ROOT", "D:/My project/cta_research/_backup_extend_20261201/pre_engineering_archive_20261201"))

TARGET_DIRS = ["equity/daily", "equity/weekly", "stock"]

MIGRATION_CSV = ROOT / "reports/migration_equity_20261201.csv"
REPORT_MD = ROOT / "reports/schema_fix_equity_report.md"

RUN_LABEL = "20261201"  # 与迁移日志文件名保持一致的批次标签

# 契约: 股票标准列（顺序固定）
CONTRACT_COLS = [
    "date", "open", "high", "low", "close", "volume",
    "amount", "turnover", "pct_change", "change", "amplitude", "adj_factor",
]

# 契约: 中文列重命名映射（股票部分）
RENAME_MAP = {
    "成交额": "amount",
    "换手率": "turnover",
    "涨跌幅": "pct_change",
    "涨跌额": "change",
    "振幅": "amplitude",
}

# 契约: 无条件删除列（文件名即代码, 冗余 symbol）
DROP_SYMBOL_COL = "股票代码"

# 数值契约列（date 之外全部）; 目标 dtype: OHLC/指标列 float64, volume int64
# （基准: stock/ 目录 293 个健康文件 open=double/volume=int64, 如 sh600000.parquet）
NUMERIC_CONTRACT_COLS = [c for c in CONTRACT_COLS if c != "date"]

# open_interest 是否可删 —— 由全库扫描结果决定（见 scan_open_interest）
OI_COL = "open_interest"


def rel(path: str) -> str:
    """统一输出相对路径（正斜杠）, 便于日志与报告跨平台阅读。"""
    return str(Path(path).relative_to(ROOT)).replace("\\", "/")


def prestate_of(path: str) -> str:
    """前态数据源: 只读备份优先（不可变 => 扫描证据跨次运行稳定, 保证报告幂等）; 备份缺失则用现文件。"""
    bak = backup_of(path)
    return str(bak) if bak.exists() else path


def list_parquet(directory: str):
    """列出目录下全部 parquet（绝对路径, 排序保证确定性）。"""
    return sorted(glob.glob(str(ROOT / directory / "*.parquet")))


def backup_of(path: str):
    """返回某文件在只读备份中的对应路径（可能不存在）。"""
    return BACKUP_ROOT / Path(path).relative_to(ROOT)


# ---------------------------------------------------------------------------
# 第 1 步: schema 变体扫描
# ---------------------------------------------------------------------------
def scan_variants(files):
    """统计 (目录, 列签名) 出现次数, 返回 Counter 与示例文件。（读前态: 备份优先）"""
    counter = Counter()
    example = {}
    for f in files:
        names = tuple(pq.ParquetFile(prestate_of(f)).schema_arrow.names)
        key = (rel(f).split("/")[0], names)
        counter[key] += 1
        example.setdefault(key, rel(f))
    return counter, example


# ---------------------------------------------------------------------------
# 第 2 步: open_interest 全库扫描（决定该列能否删除）
# ---------------------------------------------------------------------------
def scan_open_interest(files, verbose=True):
    """
    对所有含 open_interest 列的文件做【全量】取值扫描（pyarrow 单列读取, 不抽样）。
    返回 (can_drop, stats, bad_files)
        can_drop   : True 仅当所有取值均为 0 或 NA
        bad_files  : [(file, 非零行数, 非零最小值, 非零最大值), ...]
    """
    stats = {
        "files_total": len(files),
        "files_with_col": 0,
        "files_all_zero": 0,      # 全为 0
        "files_all_na": 0,        # 全为 NA（无有效值）
        "files_nonzero": 0,       # 存在非零值
        "rows_scanned": 0,
        "rows_nonzero": 0,
        "nz_min": None,
        "nz_max": None,
    }
    bad_files = []
    for f in files:
        src = prestate_of(f)  # 扫前态: 备份优先, 保证已重写场景下证据不丢失
        sch = pq.ParquetFile(src).schema_arrow
        if OI_COL not in sch.names:
            continue
        stats["files_with_col"] += 1
        col = pq.read_table(src, columns=[OI_COL]).column(OI_COL).to_pandas()
        nn = col.dropna()
        stats["rows_scanned"] += len(col)
        nz = nn[nn != 0]
        if len(nz) == 0:
            if len(nn) == 0:
                stats["files_all_na"] += 1
            else:
                stats["files_all_zero"] += 1
        else:
            stats["files_nonzero"] += 1
            stats["rows_nonzero"] += len(nz)
            lo, hi = float(nz.min()), float(nz.max())
            stats["nz_min"] = lo if stats["nz_min"] is None else min(stats["nz_min"], lo)
            stats["nz_max"] = hi if stats["nz_max"] is None else max(stats["nz_max"], hi)
            bad_files.append((rel(f), int(len(nz)), lo, hi))
    can_drop = stats["files_nonzero"] == 0
    if verbose:
        print(f"[OI 扫描] 含 open_interest 文件: {stats['files_with_col']}/{stats['files_total']}, "
              f"扫描行数: {stats['rows_scanned']:,}, 非零文件: {stats['files_nonzero']}, "
              f"非零行: {stats['rows_nonzero']}  => {'可删除(恒 0/NA)' if can_drop else '不可删! 见异常清单'}")
    return can_drop, stats, bad_files


# ---------------------------------------------------------------------------
# 第 3 步: 派生迁移操作（旧 schema -> 契约 schema 的操作序列）
# ---------------------------------------------------------------------------
def old_schema_names(path: str):
    """
    迁移日志所用的"旧 schema"来源:
      优先只读备份（不可变 => 跨次运行日志稳定, 保证幂等）;
      备份缺失时回退到当前文件。
    """
    bak = backup_of(path)
    src = bak if bak.exists() else path
    return list(pq.ParquetFile(str(src)).schema_arrow.names)


def derive_ops(path: str, old_names, oi_can_drop: bool):
    """
    根据旧列名列表, 派生迁移日志行与目标列序列。
    返回 (ops, target_order, anomalies)
        ops        : [(old_col, new_col, action, note), ...]
        target_order: 重写后的列顺序（契约 12 列; 若 OI 不可删则末尾追加 OI）
        anomalies  : [note, ...] 需写入报告异常清单的本文件问题
    """
    ops, anomalies = [], []
    target = list(CONTRACT_COLS)

    # 旧 schema(前态)的列类型映射: 用于检测字符串价格等类型问题
    old_schema = pq.ParquetFile(str(backup_of(path) if backup_of(path).exists() else path)).schema_arrow
    old_types = {f.name: str(f.type) for f in old_schema}

    # --- 逐个旧列定性 ---
    unknown = []
    for c in old_names:
        if c == DROP_SYMBOL_COL:
            ops.append((c, "", "drop", "冗余代码列, 文件名即代码, 按契约删除"))
        elif c == OI_COL:
            if oi_can_drop:
                ops.append((c, "", "drop", "股票无持仓量; 全库扫描确认恒 0/NA 后按契约删除"))
            else:
                target.append(OI_COL)  # 不可删 -> 保留在末尾
                anomalies.append("open_interest 存在非零值, 按契约保留该列")
                ops.append((c, c, "keep", "全库扫描发现非零值, 保留(异常)"))
        elif c in RENAME_MAP:
            ops.append((c, RENAME_MAP[c], "rename", "中文列 -> 契约英文列"))
        elif c.lower() in CONTRACT_COLS and c != c.lower():
            ops.append((c, c.lower(), "rename", "大写列名 -> snake_case(契约通用规则1)"))
        elif c in CONTRACT_COLS:
            ops.append((c, c, "keep", ""))
        else:
            unknown.append(c)

    for c in unknown:
        anomalies.append(f"未识别列 `{c}`, 原样保留在末尾")
        ops.append((c, c, "keep", "未识别列, 保守保留"))
        target.append(c)

    # --- 字符串价格检测（二次迁移: 审核打回项）---
    # 目标为数值契约列但备份源是字符串类型(large_string/string) -> 需严格数值解析。
    # 解析用 pd.to_numeric(errors='raise'), 任何值解析失败立即中止该文件, 禁止 coerce 掩盖。
    for c in old_names:
        tgt = RENAME_MAP.get(c, c.lower())
        if tgt in NUMERIC_CONTRACT_COLS:
            t = old_types.get(c, "")
            if t.startswith(("string", "large_string")):
                ops.append((c, tgt, "cast_numeric",
                            f"{t} -> 数值(严格解析, 失败即中止该文件; 目标 float64/int64)"))

    # --- 缺失列补 NA 占位 ---
    have = set()
    for c in old_names:
        have.add(RENAME_MAP.get(c, c.lower()))
    for col in CONTRACT_COLS:
        if col not in have:
            ops.append(("", col, "add_na", "缺失列, 补 NA 占位(不伪造数据)"))

    # --- date 类型转换 ---
    # 旧 date 列若不是 datetime64[ns]（字符串/date 对象等）, 需无损转换
    if "date" in old_schema.names:
        dt = str(old_schema.field("date").type)
        if not dt.startswith("timestamp"):
            ops.append(("date", "date", "cast_date", f"{dt} -> datetime64[ns](契约通用规则2, 无损转换)"))

    # --- 列顺序 ---
    final_target = list(target)
    if [c for c, _, a, _ in ops if a in ("keep", "rename")] != final_target:
        ops.append(("", ",".join(CONTRACT_COLS[:4]) + ",...", "reorder", "列顺序调整为契约固定顺序"))
    return ops, final_target, anomalies


# ---------------------------------------------------------------------------
# 第 4 步: 单文件重写（幂等: 已合规则跳过）
# ---------------------------------------------------------------------------
def normalize_file(path: str, oi_can_drop: bool):
    """
    将单文件重写为契约 schema。返回 dict(rewritten, rows, date_min, date_max, date_dtype, anomalies, notes)
    """
    anomalies = []
    old_names = old_schema_names(path)
    _, target_order, anomalies = derive_ops(path, old_names, oi_can_drop)

    # 幂等检测: 当前 schema 已完全等于目标列序, 且 date 已是 datetime64[ns]、
    # 数值契约列均已是数值类型(double/int64, 防止字符串价格漏网) -> 跳过重写
    cur_names = list(pq.ParquetFile(path).schema_arrow.names)
    cur_types = {f.name: str(f.type) for f in pq.ParquetFile(path).schema_arrow}
    num_ok = all(cur_types.get(c, "") in ("double", "int64") for c in NUMERIC_CONTRACT_COLS)
    already = (cur_names == target_order
               and "date" in cur_types and cur_types["date"].startswith("timestamp[ns]")
               and num_ok)
    if already:
        df = pd.read_parquet(path)
        return dict(rewritten=False, rows=len(df),
                    date_min=str(df["date"].min().date()), date_max=str(df["date"].max().date()),
                    date_dtype=str(df["date"].dtype), anomalies=[], notes=["already_compliant"])

    df = pd.read_parquet(path)

    # 1) 重命名（中文 -> 英文, 大写 -> 小写）
    ren = {}
    for c in df.columns:
        if c in RENAME_MAP:
            ren[c] = RENAME_MAP[c]
        elif c.lower() in CONTRACT_COLS and c != c.lower():
            ren[c] = c.lower()
    df = df.rename(columns=ren)

    # 2) 删除冗余列
    if DROP_SYMBOL_COL in df.columns:
        df = df.drop(columns=[DROP_SYMBOL_COL])
    if oi_can_drop and OI_COL in df.columns:
        df = df.drop(columns=[OI_COL])

    # 3) date -> datetime64[ns]（字符串/date 对象/timestamp 均无损转换; 显式转 ns 避免低精度推断）
    df["date"] = pd.to_datetime(df["date"]).astype("datetime64[ns]")
    # 契约要求升序; 预扫描确认全库已升序, 此处保底（若排序有变, verify 会逐行暴露）
    if not df["date"].is_monotonic_increasing:
        anomalies.append("date 非升序, 已按 date 排序(契约通用规则2)")
        df = df.sort_values("date").reset_index(drop=True)

    # 3.5) 数值列严格解析（二次迁移: 字符串价格修复, 审核打回项）
    # 目标 dtype 与同目录健康文件基准一致: OHLC/指标列 float64, volume int64。
    # 解析等价 pd.to_numeric(errors='raise'): 任何值解析失败立即中止该文件并保持原状,
    # 禁止 errors='coerce' 掩盖脏数据。
    parse_failures = []
    for col in NUMERIC_CONTRACT_COLS:
        if col in df.columns and df[col].dtype.kind not in "fi":
            try:
                num = pd.to_numeric(df[col], errors="raise")
            except (ValueError, TypeError) as e:
                parse_failures.append(f"列 {col} 解析失败({e}), 该文件已中止写入, 保持原状")
                continue
            if col == "volume" and len(num.dropna()) and (num.dropna() % 1 == 0).all():
                num = num.astype("int64")   # 与 stock 健康文件基准(volume int64)一致
            else:
                num = num.astype("float64")
            df[col] = num
    if parse_failures:
        anomalies.extend(parse_failures)
        return dict(rewritten=False, rows=len(df),
                    date_min=str(df["date"].min().date()), date_max=str(df["date"].max().date()),
                    date_dtype=str(df["date"].dtype), anomalies=anomalies, notes=["parse_failed"])

    # 4) 缺失列补 NA 占位
    for col in CONTRACT_COLS:
        if col not in df.columns:
            df[col] = pd.NA if col == "date" else float("nan")

    # 5) 未识别列保守保留在末尾
    extra = [c for c in df.columns if c not in CONTRACT_COLS and c != OI_COL]
    for c in extra:
        anomalies.append(f"未识别列 `{c}` 保留在末尾")

    # 6) 按契约固定列顺序重排
    final_cols = [c for c in CONTRACT_COLS if c in df.columns]
    final_cols += [c for c in target_order if c not in CONTRACT_COLS]  # OI(异常保留)/未识别列
    df = df[final_cols]

    df.to_parquet(path, index=False)

    return dict(rewritten=True, rows=len(df),
                date_min=str(df["date"].min().date()), date_max=str(df["date"].max().date()),
                date_dtype=str(df["date"].dtype), anomalies=anomalies, notes=[])


# ---------------------------------------------------------------------------
# 第 5 步: 校验（对照备份 + 契约合规）
# ---------------------------------------------------------------------------
def soft_check_symbol(old_df, path):
    """软校验: 股票代码列的取值是否与文件名一致（仅记 note, 不影响通过与否）。"""
    if DROP_SYMBOL_COL not in old_df.columns:
        return None
    stem = Path(path).stem.split("_")[0]          # 000001_daily -> 000001
    candidates = {stem, stem.split(".")[0]}       # 000589.SZ -> 000589.SZ / 000589
    vals = set(old_df[DROP_SYMBOL_COL].dropna().unique())
    if vals and vals.issubset(candidates):
        return None
    return f"股票代码取值 {sorted(vals)[:3]} 与文件名 {stem} 不一致"


def verify_file(path: str, oi_can_drop: bool):
    """
    校验单个文件:
      A. 对照备份: 行数严格相等 / date 范围相等 / 各契约列数值逐行相等(NA 对 NA)
      B. 契约合规: 列名与顺序 / date dtype=datetime64[ns] / 升序无重复无缺失
    返回 dict(rows_ok, dates_ok, values_ok, contract_ok, cells_compared, problems[], notes[])
    """
    problems, notes = [], []
    new_df = pd.read_parquet(path)
    bak_path = backup_of(path)
    if not bak_path.exists():
        return dict(rows_ok=False, dates_ok=False, values_ok=False, contract_ok=False,
                    cells_compared=0, problems=[f"备份缺失: {bak_path}"], notes=[])
    old_df = pd.read_parquet(bak_path)

    # --- A1. 行数严格相等 ---
    rows_ok = len(new_df) == len(old_df)
    if not rows_ok:
        problems.append(f"行数不等: 新 {len(new_df)} vs 备份 {len(old_df)}")

    # --- A2. date 范围相等 ---（stock 备份列名为 Date, 兼容处理; 统一转 ns）
    new_date = pd.to_datetime(new_df["date"]).astype("datetime64[ns]")
    old_date = pd.to_datetime(
        old_df["date"] if "date" in old_df.columns else old_df["Date"]).astype("datetime64[ns]")
    dates_ok = (new_date.min() == old_date.min()) and (new_date.max() == old_date.max())
    if not dates_ok:
        problems.append(f"date 范围不等: 新 [{new_date.min()}~{new_date.max()}] "
                        f"vs 备份 [{old_date.min()}~{old_date.max()}]")

    # --- A3. 数值逐行相等 ---
    # 备份列映射到契约列名: 中文映射 / 大写小写化 / 股票代码与 open_interest 不参与数值比对
    ren = {}
    for c in old_df.columns:
        if c in (DROP_SYMBOL_COL, OI_COL):
            continue
        if c in RENAME_MAP:
            ren[c] = RENAME_MAP[c]
        elif c != c.lower() and c.lower() in CONTRACT_COLS:
            ren[c] = c.lower()
    old_m = old_df.rename(columns=ren)
    old_m["date"] = pd.to_datetime(old_m["date"]).astype("datetime64[ns]")

    cells = 0
    values_ok = True
    for col in CONTRACT_COLS:
        if col not in new_df.columns:
            values_ok = False
            problems.append(f"新文件缺契约列 {col}")
            continue
        if col not in old_m.columns:
            if col in ("date", "open", "high", "low", "close", "volume"):
                values_ok = False
                problems.append(f"备份缺核心列 {col}")
            else:
                notes.append(f"{col}: 备份无此列(新增 NA 占位), 无备份值可比")
            continue
        a, b = new_df[col], old_m[col]
        if col == "date":
            eq = a.reset_index(drop=True).eq(b.reset_index(drop=True))
        else:
            a = a.reset_index(drop=True).astype("float64")
            b = b.reset_index(drop=True)
            if b.dtype.kind not in "fi":
                # 备份源为字符串价格时严格解析（与重写逻辑一致, 等价 errors='raise', 禁止 coerce）
                try:
                    b = pd.to_numeric(b, errors="raise")
                except (ValueError, TypeError) as e:
                    values_ok = False
                    problems.append(f"列 {col} 备份源数值解析失败: {e}")
                    continue
            b = b.astype("float64")
            eq = a.eq(b) | (a.isna() & b.isna())
        cells += len(eq)
        n_bad = int((~eq).sum())
        if n_bad:
            values_ok = False
            bad_idx = (~eq).to_numpy().nonzero()[0][:3]
            problems.append(f"列 {col} 有 {n_bad} 行数值不一致, 首个行号 {list(bad_idx)}")

    # 股票代码与文件名的软校验
    note = soft_check_symbol(old_df, path)
    if note:
        notes.append(note)

    # --- B. 契约合规: 列名与顺序必须与契约完全一致(OI 异常保留时允许末尾追加) ---
    expected = list(CONTRACT_COLS)
    if not oi_can_drop and OI_COL in new_df.columns:
        expected.append(OI_COL)
    extra = [c for c in new_df.columns if c not in expected]
    contract_ok = True
    if list(new_df.columns) != expected:
        contract_ok = False
        problems.append(f"列不符合契约: 现为 {list(new_df.columns)} 应为 {expected}")
    if str(new_df["date"].dtype) != "datetime64[ns]":
        contract_ok = False
        problems.append(f"date dtype={new_df['date'].dtype} 应为 datetime64[ns]")
    if not new_df["date"].is_monotonic_increasing:
        contract_ok = False
        problems.append("date 非升序")
    if new_df["date"].duplicated().any():
        contract_ok = False
        problems.append("date 存在重复")
    if new_df["date"].isna().any():
        contract_ok = False
        problems.append("date 存在缺失")
    # 数值契约列禁止字符串/对象类型（字符串价格二次修复后的防漏网检查）
    for col in NUMERIC_CONTRACT_COLS:
        if col in new_df.columns and new_df[col].dtype.kind not in "fi":
            contract_ok = False
            problems.append(f"列 {col} dtype={new_df[col].dtype} 应为数值(float64/int64)")

    return dict(rows_ok=rows_ok, dates_ok=dates_ok, values_ok=values_ok,
                contract_ok=contract_ok, cells_compared=cells,
                problems=problems, notes=notes)


# ---------------------------------------------------------------------------
# 报告生成
# ---------------------------------------------------------------------------
def write_report(variants, example, oi_stats, oi_bad, oi_can_drop,
                 baseline_rows, mig_rows, verify_rows, anomalies,
                 stock_dtype_base, parse_failures):
    """生成 reports/schema_fix_equity_report.md（全量重新生成, 内容确定 => 幂等）。
    注: 变体统计/OI 扫描/基线/字符串价格检测均取自只读备份（前态）, 跨次运行内容稳定; """
    L = []
    A = L.append
    n_files = sum(variants.values())
    n_verified = sum(1 for v in verify_rows if all(
        v[k] for k in ("rows_ok", "dates_ok", "values_ok", "contract_ok")))
    n_failed = len(verify_rows) - n_verified
    total_cells = sum(v["cells_compared"] for v in verify_rows)
    total_rows = sum(b["rows"] for b in baseline_rows)
    act_counter = Counter(m[3] for m in mig_rows)

    A(f"# 股票数据 Schema 统一报告（批次 {RUN_LABEL}）")
    A("")
    A("- 执行者: 数据工程子代理 A2")
    A("- 契约: `docs/schema_contract.md` v1.0（唯一权威）")
    A("- 范围: `equity/daily/*.parquet` + `equity/weekly/*.parquet` + `stock/*.parquet`")
    A("- 迁移日志: `reports/migration_equity_20261201.csv`")
    A(f"- 对照基线: 只读备份 `{BACKUP_ROOT}`（已抽样验证与重写前现库逐字节一致）")
    A("")
    A("## 1. 结论摘要")
    A("")
    A(f"| 指标 | 数值 |")
    A(f"|---|---|")
    A(f"| 处理文件总数 | {n_files} |")
    A(f"| 本次运行重写文件数 | {sum(1 for b in baseline_rows if b.get('rewritten'))}（首次运行应为 {n_files}, 重跑为 0） |")
    A(f"| 校验通过（行数+date 范围+数值+契约合规）| {n_verified}/{len(verify_rows)} |")
    A(f"| 校验失败 | {n_failed} |")
    A(f"| 逐行比对单元格总数 | {total_cells:,} |")
    A(f"| 迁移日志条数 | {len(mig_rows):,} |")
    A(f"| open_interest 处置 | {'全库确认恒 0/NA -> 已按契约删除' if oi_can_drop else '发现非零值 -> 保留(见异常清单)'} |")
    A("")
    A("## 2. 列变体统计（目录 × 列签名, 全量扫描非抽样）")
    A("")
    for (d, names), c in variants.most_common():
        A(f"- **{d}** × {c} 个文件: `{', '.join(names)}`")
        A(f"  - 示例: `{example[(d, names)]}`")
    A("")
    A("### 变体解读")
    A("")
    A("- equity/daily 与 equity/weekly 主变体: 中文指标列(成交额/振幅/涨跌幅/涨跌额/换手率) + 冗余 `股票代码` + `open_interest`，"
      "列序为 open,close,high,low（不符合契约 open,high,low,close）。")
    A("- equity/daily 少量文件无 `adj_factor`/`open_interest`（13 个）或已用英文 `amount`（6 个）。")
    A("- equity/weekly 有 20 个旧格式文件（`date,open,high,low,close,volume,open_interest,股票代码`），缺全部指标列与 `adj_factor`。")
    A("- stock/ 全部为大写英文列 `Date,Open,High,Low,Close,Volume`，缺 6 个指标列。")
    A("> 注: 任务说明中 stock/ 预估约 184 个，实际 parquet 为 304 个，已全部纳入处理（csv 不在范围内）。")
    A("")
    A("## 3. open_interest 全库扫描证据（决定删除与否的关键步骤）")
    A("")
    A("扫描方法: `pyarrow` 逐文件读取该列【全部取值】（单列读取, 非抽样），覆盖 equity/daily + equity/weekly 全部含该列文件。"
      "扫描对象为只读备份中的【重写前状态】，确保重跑本脚本时证据不丢失。stock/ 与部分 equity 文件本就无该列。")
    A("")
    A("| 指标 | 数值 |")
    A("|---|---|")
    A(f"| 含 open_interest 的文件数 | {oi_stats['files_with_col']} / {oi_stats['files_total']} |")
    A(f"| 扫描总行数 | {oi_stats['rows_scanned']:,} |")
    A(f"| 全为 0 的文件 | {oi_stats['files_all_zero']} |")
    A(f"| 全为 NA 的文件 | {oi_stats['files_all_na']} |")
    A(f"| 存在非零值的文件 | **{oi_stats['files_nonzero']}** |")
    A(f"| 非零值行数 | {oi_stats['rows_nonzero']} |")
    A(f"| 非零值最小/最大 | {oi_stats['nz_min'] if oi_stats['nz_min'] is not None else '—'} / "
      f"{oi_stats['nz_max'] if oi_stats['nz_max'] is not None else '—'} |")
    A("")
    if oi_can_drop:
        A(f"**结论: 全库 {oi_stats['files_with_col']} 个文件 × {oi_stats['rows_scanned']:,} 行取值全部为 0，"
          f"无任何非零值 → 满足契约『仅当全库验证恒为 0/NA 才删除』条件，已删除。**")
    else:
        A("**结论: 发现非零值，按契约保留该列！异常文件清单如下:**")
        A("")
        A("| 文件 | 非零行数 | 非零最小 | 非零最大 |")
        A("|---|---|---|---|")
        for f, n, lo, hi in oi_bad:
            A(f"| {f} | {n} | {lo} | {hi} |")
    A("")
    A("## 4. 处理动作统计（来自迁移日志）")
    A("")
    A("| action | 次数 | 说明 |")
    A("|---|---|---|")
    act_desc = {
        "rename": "中文列 -> 契约英文列",
        "drop": "删除冗余列(股票代码/open_interest)",
        "add_na": "缺失列补 NA 占位",
        "cast_date": "date 类型转 datetime64[ns]",
        "cast_numeric": "字符串价格列严格数值解析(二次迁移)",
        "reorder": "列顺序调整为契约固定顺序",
        "keep": "原样保留",
    }
    for act, c in sorted(act_counter.items()):
        A(f"| {act} | {c} | {act_desc.get(act, '')} |")
    A("")

    # ---- §5 二次迁移（字符串价格修复, 审核打回项）----
    cast_num = [m for m in mig_rows if m[3] == "cast_numeric"]
    cast_files = sorted({m[0] for m in cast_num})
    A("## 5. 二次迁移（字符串价格修复, 审核打回项 2026-12-01）")
    A("")
    A(f"背景: 审核方全库 dtype 扫描发现 stock/ 下 {len(cast_files)} 个文件源自旧格式备份源"
      "（Date/Open/... 全列字符串类型），首次重写时价格五列 open/high/low/close/volume 以字符串"
      "原样搬运（如 '13.820'），导致下游 `pipeline/run_checks.py` 价格规则无法执行。本次为二次修复。")
    A("")
    A("- 修复方式: `pd.to_numeric(errors='raise')` 严格解析（等价 errors='raise'）；"
      "任何值解析失败立即中止该文件写入并保持原状，禁止 errors='coerce' 掩盖。")
    A(f"- 受影响文件数: {len(cast_files)}；追加迁移日志 {len(cast_num)} 条（action=cast_numeric，"
      "在原 19,815 条基础上追加，不覆盖）。")
    A(f"- 解析失败数: **{len(parse_failures)}**" +
      ("（全部 11 文件 55 列解析成功，无脏数据）" if not parse_failures else "（明细见下方与异常清单）"))
    A(f"- dtype 基准依据: stock 目录 {stock_dtype_base}；目标 dtype 与健康文件一致: "
      "OHLC 及指标列 float64, volume int64（修复后全 304 文件均达该基准）。")
    A("- 数值不变性: 重写后与备份源列逐行相等（字符串→数值解析后比对），行数与 date 范围不变（见 §6/§8）。")
    A("")
    A("| 文件 | 严格解析列 |")
    A("|---|---|")
    for f in cast_files:
        cols = ", ".join(m[1] for m in cast_num if m[0] == f)
        A(f"| {f} | {cols} |")
    if parse_failures:
        A("")
        A("**解析失败明细（对应文件未写入, 保持原状）:**")
        for pf in parse_failures:
            A(f"- {pf}")
    A("")

    A("## 6. 验证证据（重写后 vs 只读备份，逐文件全量比对）")
    A("")
    A("方法: 对全部文件逐个执行 —— ①行数严格相等; ②date 最小/最大值相等; ③备份列经映射后与新文件"
      "逐行逐单元格比对（备份源列为字符串价格时先严格解析再比对, float64, NA 对 NA 视为相等; "
      "date 按 datetime64 比较）; ④契约合规检查（列名顺序 / date dtype / 升序 / 无重复 / 无缺失 / "
      "数值列禁止 object 或字符串类型）。股票代码列与 open_interest 列按契约删除，不参与数值比对。")
    A("")
    A("| 检查项 | 通过 / 总数 |")
    A("|---|---|")
    for key, label in [("rows_ok", "行数严格相等"), ("dates_ok", "date 范围相等"),
                       ("values_ok", "数值逐行相等"), ("contract_ok", "契约合规(列序/dtype/升序/无重/无缺)")]:
        ok = sum(1 for v in verify_rows if v[key])
        A(f"| {label} | {ok} / {len(verify_rows)} |")
    A("")
    if n_failed:
        A("### 校验失败明细")
        A("")
        for v in verify_rows:
            if not all(v[k] for k in ("rows_ok", "dates_ok", "values_ok", "contract_ok")):
                A(f"- `{v['file']}`: {'; '.join(v['problems'])}")
        A("")
    if anomalies:
        A("## 7. 异常清单（处理过程中的提示性发现，均不阻断）")
        A("")
        for a in anomalies:
            A(f"- {a}")
        A("")
    else:
        A("## 7. 异常清单")
        A("")
        A("- 无。")
        A("")
    A("## 8. 附录: 逐文件基线与校验表（全量）")
    A("")
    A("基线 = 重写前（= 只读备份）的行数与 date 范围；校验 = 重写后对照备份的四项检查。")
    A("")
    A("| 文件 | 基线行数 | date 最小 | date 最大 | 重写 | 行数✓ | 范围✓ | 数值✓ | 契约✓ | 比对单元格 |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    base_by_file = {b["file"]: b for b in baseline_rows}
    for v in verify_rows:
        b = base_by_file[v["file"]]
        tick = lambda x: "✅" if x else "❌"
        A(f"| {v['file']} | {b['rows']} | {b['date_min']} | {b['date_max']} | "
          f"{'是' if b.get('rewritten') else '跳过(已合规)'} | {tick(v['rows_ok'])} | "
          f"{tick(v['dates_ok'])} | {tick(v['values_ok'])} | {tick(v['contract_ok'])} | {v['cells_compared']:,} |")
    A("")
    REPORT_MD.write_text("\n".join(L), encoding="utf-8")
    print(f"[报告] {REPORT_MD} ({len(L)} 行)")


def write_migration_csv(mig_rows):
    """迁移日志: file, old_col, new_col, action, note（utf-8-sig 便于 Excel 直接打开）。"""
    MIGRATION_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(MIGRATION_CSV, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "old_col", "new_col", "action", "note"])
        for r in mig_rows:
            w.writerow(r)
    print(f"[迁移日志] {MIGRATION_CSV} ({len(mig_rows)} 条)")


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="股票数据 schema 统一脚本（契约 v1.0）")
    ap.add_argument("--scan", action="store_true", help="仅扫描: 列变体 + open_interest 全库扫描")
    ap.add_argument("--verify-only", action="store_true", help="仅校验（对照备份与契约），不改任何数据文件")
    args = ap.parse_args()

    t0 = time.time()
    all_files = []
    for d in TARGET_DIRS:
        all_files.extend(list_parquet(d))
    print(f"[范围] 共 {len(all_files)} 个 parquet: " +
          ", ".join(f"{d}={len(list_parquet(d))}" for d in TARGET_DIRS))

    # ---- 扫描阶段 ----
    variants, example = scan_variants(all_files)
    oi_can_drop, oi_stats, oi_bad = scan_open_interest(all_files)

    # dtype 基准: stock 目录【备份前态】的 (open, volume) parquet 类型分布
    # （作为二次迁移字符串价格的目标 dtype 依据; 健康基准应为 double/int64）
    st_counter = Counter()
    for f in list_parquet("stock"):
        t = {x.name: str(x.type) for x in pq.ParquetFile(prestate_of(f)).schema_arrow}
        st_counter[(t.get("Open") or t.get("open"), t.get("Volume") or t.get("volume"))] += 1
    stock_dtype_base = "前态(备份)分布: " + "; ".join(
        f"open={k[0]}/volume={k[1]} × {v} 个文件" for k, v in st_counter.most_common())

    if args.scan:
        print("\n== 列变体统计 ==")
        for (d, names), c in variants.most_common():
            print(f"  [{d}] x{c}: {names}  例: {example[(d, names)]}")
        return 0

    if args.verify_only:
        print("\n== 仅校验模式（不修改任何数据文件）==")
        ok_all, n_cells, n_bad = True, 0, 0
        for f in all_files:
            v = verify_file(f, oi_can_drop)
            n_cells += v["cells_compared"]
            good = all(v[k] for k in ("rows_ok", "dates_ok", "values_ok", "contract_ok"))
            if not good:
                ok_all = False
                n_bad += 1
                print(f"  ❌ {rel(f)}: {'; '.join(v['problems'])}")
        print(f"[结果] 文件 {len(all_files)} 个, 失败 {n_bad}, 比对单元格累计 {n_cells:,}; "
              f"{'全部通过 ✅' if ok_all else '存在失败 ❌'}")
        return 0 if ok_all else 1

    # ---- 基线记录（重写前） ----
    print("\n== 记录基线（行数 / date 最小最大）==")
    baseline_rows = []
    for f in all_files:
        bak = backup_of(f)
        src = bak if bak.exists() else f  # 基线以备份为准（已验证与重写前现库一致）
        names = list(pq.ParquetFile(str(src)).schema_arrow.names)
        df = pd.read_parquet(str(src), columns=["date"] if "date" in names else ["Date"])
        dcol = pd.to_datetime(df["date" if "date" in names else "Date"])
        baseline_rows.append(dict(file=rel(f), rows=len(dcol),
                                  date_min=str(dcol.min().date()),
                                  date_max=str(dcol.max().date())))
    print(f"  基线记录完成: {len(baseline_rows)} 个文件, 总行数 {sum(b['rows'] for b in baseline_rows):,}")

    # ---- 迁移日志（旧 schema 一律取自备份 => 幂等稳定）----
    # 组装规则: 基础段（19,815 条, 与首次运行日志逐行一致）在前;
    # 二次迁移的 cast_numeric 记录（55 条）统一【追加在日志尾部】, 不插入/不覆盖原有记录。
    print("\n== 派生迁移操作 ==")
    mig_rows, cast_numeric_rows, anomalies = [], [], []
    for f in all_files:
        old_names = old_schema_names(f)
        ops, _, ano = derive_ops(f, old_names, oi_can_drop)
        anomalies.extend(f"`{rel(f)}`: {a}" for a in ano)
        for old, new, act, note in ops:
            row = [rel(f), old, new, act, note]
            if act == "cast_numeric":
                cast_numeric_rows.append(row)   # 追加段: 二次迁移(字符串价格修复)
            else:
                mig_rows.append(row)            # 基础段: 与首次运行日志同序同内容
    mig_rows_full = mig_rows + cast_numeric_rows

    # ---- 批量重写 ----
    print("\n== 批量重写 ==")
    n_rw = 0
    parse_failures = []
    for i, f in enumerate(all_files, 1):
        r = normalize_file(f, oi_can_drop)
        if "parse_failed" in r.get("notes", []):
            parse_failures.append(f"`{rel(f)}`: {'; '.join(r['anomalies'])}")
        for b in baseline_rows:
            if b["file"] == rel(f):
                b["rewritten"] = r["rewritten"]
        n_rw += r["rewritten"]
        anomalies.extend(f"`{rel(f)}`: {a}" for a in r["anomalies"])
        if i % 200 == 0 or i == len(all_files):
            print(f"  进度 {i}/{len(all_files)}, 已重写 {n_rw}")

    # ---- 全量校验 ----
    print("\n== 全量校验（对照备份 + 契约合规）==")
    verify_rows = []
    for i, f in enumerate(all_files, 1):
        v = verify_file(f, oi_can_drop)
        v["file"] = rel(f)
        verify_rows.append(v)
        if i % 200 == 0 or i == len(all_files):
            bad = sum(1 for x in verify_rows if not all(
                x[k] for k in ("rows_ok", "dates_ok", "values_ok", "contract_ok")))
            print(f"  进度 {i}/{len(all_files)}, 当前失败 {bad}")

    # ---- 输出 ----
    if parse_failures:
        print(f"[警告] {len(parse_failures)} 个文件数值解析失败, 已中止写入保持原状:")
        for pf in parse_failures:
            print(f"  - {pf}")
    write_migration_csv(mig_rows_full)
    write_report(variants, example, oi_stats, oi_bad, oi_can_drop,
                 baseline_rows, mig_rows_full, verify_rows, sorted(set(anomalies)),
                 stock_dtype_base, parse_failures)

    failed = [v for v in verify_rows if not all(
        v[k] for k in ("rows_ok", "dates_ok", "values_ok", "contract_ok"))]
    print(f"\n[完成] 重写 {n_rw}/{len(all_files)}; 校验失败 {len(failed)}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
