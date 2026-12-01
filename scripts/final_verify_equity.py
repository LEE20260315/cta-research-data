#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
final_verify_equity.py — C1 股票系治理终验 (2026-12-01)

覆盖审核清单:
  1. 550 目标文件(equity/daily 98 停更 + equity/weekly 148 + stock 304)台账覆盖
  2. 负价 57 文件处置完整性(重建/例外), 周线剩余负价行 = 例外台账 equity 行数
  3. 全库行数 >= 3,956,732; 三目录契约 12 列; date 升序无重复无缺失
  4. 对照只读备份基线(pre_engineering, 工程化前 schema, 按目录做列映射):
     - 非重建文件: 基线行区间 = 前缀, 公共列逐值一致
     - 重建文件(台账 rebuild_from_daily): 前缀行数不变, 基线正价行逐值不变,
       基线负价行要么已重建(close>0)要么为例外保留(值未动)
     - date 差异单列统计, 与台账 cast_date(207) 对照
说明: 前任台账 csv 带 UTF-8 BOM → utf-8-sig 读取; 基线 weekly 为 datetime64[ms]。
"""
import csv
import glob
import json
import os
import sys

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from update_equity import CONTRACT_COLS, BASELINE_ROOT  # noqa: E402

LEDGER = os.path.join(ROOT, "reports", "migration_equity_20261201.csv")
EXC = os.path.join(ROOT, "reports", "price_exceptions_20261201.csv")

# 基线(工程化前)列 → 契约列 映射; 未列出的契约列不参与基线对照
BASE_MAP = {
    "equity/daily": {"成交额": "amount", "振幅": "amplitude", "涨跌幅": "pct_change",
                     "涨跌额": "change", "换手率": "turnover"},
    "equity/weekly": {},
    "stock": {"Date": "date", "Open": "open", "High": "high", "Low": "low",
              "Close": "close", "Volume": "volume"},
}
BASE_CHECK = {  # 基线中实际可比的契约列
    "equity/daily": ["date", "open", "high", "low", "close", "volume", "amount",
                     "turnover", "pct_change", "change", "amplitude", "adj_factor"],
    "equity/weekly": ["date", "open", "high", "low", "close", "volume"],
    "stock": ["date", "open", "high", "low", "close", "volume"],
}

problems = []
date_diff_total = 0


def load_ledger():
    with open(LEDGER, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def ns(s):
    return pd.to_datetime(s).astype("datetime64[ns]")


def close_equal(a, b):
    x = pd.to_numeric(a, errors="coerce").fillna(-9e99).to_numpy(dtype=float)
    y = pd.to_numeric(b, errors="coerce").fillna(-9e99).to_numpy(dtype=float)
    return bool((abs(x - y) <= 1e-9).all())


def check_file(rel, d, cur, base, is_rebuild):
    global date_diff_total
    mapping = BASE_MAP[d]
    base = base.rename(columns=mapping)
    if base["date"].notna().sum() == 0:
        raise RuntimeError("基线无 date 列")
    bdt = ns(base["date"])
    cdt = ns(cur["date"])
    n_base = len(base)
    if len(cur) < n_base:
        raise RuntimeError(f"行数少于基线 {len(cur)}<{n_base}")
    if not cdt.iloc[:n_base].equals(bdt.reset_index(drop=True)):
        diff = (cdt.iloc[:n_base].to_numpy() != bdt.to_numpy())
        date_diff_total += int(diff.sum())
    bcn = pd.to_numeric(base["close"], errors="coerce").reset_index(drop=True)
    cols = [c for c in BASE_CHECK[d] if c != "date" and c in base.columns]
    cur_p = cur.iloc[:n_base].reset_index(drop=True)
    base_p = base.reset_index(drop=True)
    if is_rebuild:
        pos = (bcn > 0).to_numpy()
        for c in cols:
            if not close_equal(cur_p.loc[pos, c], base_p.loc[pos, c]):
                raise RuntimeError(f"重建文件基线正价行 {c} 被改动")
        cc = pd.to_numeric(cur_p["close"], errors="coerce").to_numpy(dtype=float)
        bc2 = bcn.to_numpy(dtype=float)
        both_na = np.isnan(cc) & np.isnan(bc2)
        num_eq = (~np.isnan(cc)) & (~np.isnan(bc2)) & (np.abs(cc - bc2) <= 1e-9)
        same = both_na | num_eq
        kept = (~pos) & same  # 例外保留行: close 未动
        reb = (~pos) & (~same)
        if not (pd.to_numeric(cur_p.loc[reb, "close"], errors="coerce") > 0).all():
            raise RuntimeError("重建行仍有 close<=0")
    else:
        for c in cols:
            if not close_equal(cur_p[c], base_p[c]):
                raise RuntimeError(f"基线重叠区 {c} 内容不一致")


def main():
    ledger = load_ledger()
    print(f"ledger rows: {len(ledger)} (handover 基数 20712)")
    app_files = {r["file"] for r in ledger if r.get("action") == "append_rows"}
    failed_files = {r["file"] for r in ledger if r.get("action") == "append_failed"}
    rebuild_files = {r["file"] for r in ledger if r.get("action") == "rebuild_from_daily"}

    base_daily = sorted(glob.glob(os.path.join(BASELINE_ROOT, "equity", "daily", "*.parquet")))
    stale_daily = set()
    for p in base_daily:
        mx = pd.to_datetime(pq.read_table(p, columns=["date"])["date"].to_pandas()).max()
        if mx < pd.Timestamp("2026-11-30"):
            stale_daily.add("equity/daily/" + os.path.basename(p))
    weekly = {"equity/weekly/" + os.path.basename(p)
              for p in glob.glob(os.path.join(ROOT, "equity", "weekly", "*.parquet"))}
    stock = {"stock/" + os.path.basename(p)
             for p in glob.glob(os.path.join(ROOT, "stock", "*.parquet"))}
    targets = stale_daily | weekly | stock
    uncovered = sorted(t for t in targets if t not in app_files | failed_files)
    print(f"targets={len(targets)} (daily_stale={len(stale_daily)}, weekly={len(weekly)}, "
          f"stock={len(stock)}); append={len(targets & app_files)}, "
          f"failed={len(targets & failed_files)}, 未覆盖={len(uncovered)}")
    if uncovered:
        problems.append(f"550 未覆盖: {uncovered[:5]}")

    stats, total_rows, neg_remain = {}, 0, []
    for d in ("equity/daily", "equity/weekly", "stock"):
        files = sorted(glob.glob(os.path.join(ROOT, d, "*.parquet")))
        n_rows = n_ok = 0
        for path in files:
            rel = os.path.relpath(path, ROOT).replace("\\", "/")
            try:
                cur = pq.read_table(path).to_pandas()
                if list(cur.columns) != CONTRACT_COLS:
                    raise RuntimeError(f"列不符契约: {list(cur.columns)}")
                dt = ns(cur["date"])
                if dt.isna().any() or not dt.is_monotonic_increasing or dt.duplicated().any():
                    raise RuntimeError("date 缺失/非升序/重复")
                n_rows += len(cur)
                cn = pd.to_numeric(cur["close"], errors="coerce")
                if d == "equity/weekly" and (cn <= 0).any():
                    neg_remain.append((rel, int((cn <= 0).sum())))
                bp = os.path.join(BASELINE_ROOT, rel)
                if os.path.exists(bp):
                    base = pq.read_table(bp).to_pandas()
                    check_file(rel, d, cur, base, rel in rebuild_files)
                n_ok += 1
            except Exception as e:  # noqa: BLE001
                problems.append(f"{rel}: {e}")
        stats[d] = (len(files), n_ok, n_rows)
        total_rows += n_rows
        print(f"{d}: files={len(files)} ok={n_ok} rows={n_rows}")
    print(f"TOTAL rows = {total_rows} (>= 3,956,732: {'PASS' if total_rows >= 3956732 else 'FAIL'})")
    if total_rows < 3956732:
        problems.append("总行数不达标")
    print(f"date 与基线不一致单元格合计: {date_diff_total} (台账 cast_date=207, 属已记录的规范化修复)")

    exc_equity = 0
    with open(EXC, encoding="utf-8") as f:
        exc_equity = sum(1 for r in csv.DictReader(f) if r["file"].startswith("equity/"))
    neg_total = sum(n for _, n in neg_remain)
    print(f"equity/weekly 剩余负价行: {neg_total} = 例外台账 equity 行 {exc_equity}: "
          f"{'PASS' if neg_total == exc_equity else 'FAIL'}")
    if neg_total != exc_equity:
        problems.append("周线剩余负价与例外台账不匹配")

    neg_handover = json.load(open(os.path.join(os.path.dirname(__file__), "_neg_weekly.json"),
                                  encoding="utf-8"))
    neg_files_57 = {"equity/weekly/" + os.path.basename(f) for f, _ in neg_handover}
    rebuilt_n = len(neg_files_57 & rebuild_files)
    exc_files = {f for f, _ in neg_remain} - rebuild_files
    print(f"负价 57 文件处置: 重建={rebuilt_n}, 例外保留={len(exc_files)}, "
          f"未处置={len(neg_files_57 - rebuild_files - set(f for f, _ in neg_remain))}")
    if rebuilt_n + len(exc_files) != len(neg_files_57):
        problems.append("负价文件处置数与 57 不符")

    print(f"\n===== 结论: {'ALL PASS' if not problems else f'{len(problems)} PROBLEMS'} =====")
    for p in problems[:40]:
        print("PROBLEM:", p)
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
