#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
update_equity.py — 股票系数据幂等增量更新工具（C1, 2026-12-01）

覆盖目录: equity/daily, equity/weekly, stock
数据源:   akshare `stock_zh_a_daily`（新浪日K, 不复权）
口径验证（2026-12-01 实测, 详见 reports/governance_equity_20261201.md）:
  - legacy 脚本用的东财 stock_zh_a_hist(qfq) 端点在本环境被远端拒绝(ConnectionError),
    且 qfq 口径与现有数据不一致(600519 重叠行 qfq 平均差 35.95 元, raw 全 0 差)。
  - 现库口径 = 不复权 raw: 000001/000007/000008/600519 × 2015/2020/2026Q1 重叠区间
    OHLC 与新浪 raw 完全一致(adj_factor 恒 1.0 佐证), 故采用新浪不复权追加, 不混口径。
单位规则（逐文件自动探测, 拒绝猜测写入）:
  - 现库 daily volume=手(股/100)  — 但 stock/ volume=股(新浪原值)
  - 现库 amount 单位逐文件不一(元 或 元/100), turnover=%(新浪×100) — 一律按重叠区
    中位比值取最近的 10^k 倍数, 探测失败则放弃该文件并记失败清单
派生列: pct_change/change/amplitude 按 现库已验证的 raw 口径自收盘价推导
  (600519 全部 6052 行重叠验证 0 处不一致, 含除权日); 新浪无此三列。
周线: 由新浪日线按契约 v1.2 聚合(周五锚, date=周内最后交易日), 已验证 000001
  连续 13 周全部 12 列复现一致; 停更周的后半周作为新 bar 追加(append-only 约束)。

用法:
  python scripts/update_equity.py --dirs daily --limit 3      # 小批量试跑
  python scripts/update_equity.py                             # 全量增量(约 25 分钟)
  python scripts/update_equity.py --dirs weekly --codes 000001
  python scripts/update_equity.py --verify-only               # 只校验, 对照备份基线
"""
import argparse
import csv
import glob
import math
import os
import sys
import time
from datetime import datetime, timedelta

import numpy as np

import akshare as ak
import pandas as pd
import pyarrow.parquet as pq

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CONTRACT_COLS = ["date", "open", "high", "low", "close", "volume", "amount",
                 "turnover", "pct_change", "change", "amplitude", "adj_factor"]
LEDGER = os.path.join(ROOT, "reports", "migration_equity_20261201.csv")
CALENDAR = os.path.join(ROOT, "calendar", "trade_calendar_backup.parquet")
BASELINE_ROOT = r"D:/My project/cta_research/_backup_extend_20261201/pre_engineering_archive_20261201"

failures = []  # (file, stage, error)


# ---------------------------------------------------------------- 基础工具
def ledger_append(file, action, note):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    new = not os.path.exists(LEDGER)
    with open(LEDGER, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["file", "old_col", "new_col", "action", "note"])
        w.writerow([file, "", "", action, note])


def code_from_filename(path):
    stem = os.path.basename(path)[:-len(".parquet")]
    for suf in ("_daily", "_weekly"):
        if stem.endswith(suf):
            stem = stem[: -len(suf)]
            break
    return stem.split(".")[0]  # 去掉 .SZ/.SH


def sina_symbol(code):
    return ("sh" if code.startswith("6") else "sz") + code


def trading_cutoff(today=None):
    """最后已完成交易日: 今天(收盘后) / 上一交易日(收盘前)。日历缺失时退回今天。"""
    now = datetime.now()
    ref = (today or now.date())
    try:
        cal = pq.read_table(CALENDAR).to_pandas()
        cal["date"] = pd.to_datetime(cal["date"]).dt.date
        open_days = sorted(cal[cal["is_open"] == True]["date"].unique())  # noqa: E712
    except Exception:
        open_days = []
    cutoff = pd.Timestamp(ref)
    if open_days:
        cand = [d for d in open_days if d <= ref]
        if cand:
            cutoff = pd.Timestamp(cand[-1])
    if now.hour < 15 and cutoff == pd.Timestamp(ref):
        prev = [d for d in open_days if d < ref]
        if prev:
            cutoff = pd.Timestamp(prev[-1])
    return cutoff


def fetch_sina(sym, start, end):
    """新浪不复权日K, 3 次重试; 返回 DataFrame 或 raise。"""
    last = None
    for attempt in range(3):
        try:
            df = ak.stock_zh_a_daily(symbol=sym, start_date=start, end_date=end, adjust="")
            if df is None or len(df) == 0:
                return pd.DataFrame(columns=["date", "open", "high", "low", "close",
                                             "volume", "amount", "turnover"])
            df = df.copy()
            df["date"] = pd.to_datetime(df["date"])
            cols = ["date", "open", "high", "low", "close", "volume", "amount", "turnover"]
            for c in cols:
                if c not in df.columns:
                    df[c] = pd.NA
            return df[cols].sort_values("date").reset_index(drop=True)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 + attempt * 3)
    raise RuntimeError(f"sina fetch {sym}: {type(last).__name__}: {str(last)[:120]}")


def detect_multiplier(cur: pd.Series, new: pd.Series):
    """返回 m 使 new*m ≈ cur（取 10 的整数次幂）；数据不足/不成整次幂时 None。"""
    mask = cur.notna() & new.notna() & (new != 0) & (cur != 0)
    if mask.sum() < 3:
        return None
    r = float((cur[mask] / new[mask]).median())
    if r <= 0:
        return None
    k = round(math.log10(r))
    if abs(math.log10(r) - k) > 0.15:
        return None
    return 10.0 ** k


def decimals_of(s: pd.Series, default=4):
    v = pd.to_numeric(s, errors="coerce").dropna()
    if len(v) == 0:
        return default
    dec = 0
    for x in v.iloc[:2000]:
        t = f"{round(float(x), 6):.6f}".rstrip("0")
        if "." in t:
            dec = max(dec, len(t.split(".")[1]))
    return min(dec, 6)


def cast_volume(old_vol_dtype, series):
    if old_vol_dtype.kind in "iu":
        return pd.to_numeric(series, errors="coerce").round(0).astype("Int64").astype(old_vol_dtype)
    return pd.to_numeric(series, errors="coerce").astype("float64")


def load_old(path):
    df = pq.read_table(path).to_pandas()
    if list(df.columns) != CONTRACT_COLS:
        raise RuntimeError(f"schema 列序不符契约: {list(df.columns)}")
    df["date"] = pd.to_datetime(df["date"])
    if not df["date"].is_monotonic_increasing or df["date"].duplicated().any():
        raise RuntimeError("存量 date 非严格升序/有重复")
    return df


def finalize_and_write(path, old, new_rows, rel, old_max):
    """拼接/校验/写盘/复读自检。返回写入行数。"""
    n_new = len(new_rows)
    out = pd.concat([old, new_rows], ignore_index=True) if n_new else old
    # 自检 1: 行数
    assert len(out) == len(old) + n_new, f"行数不自洽 {len(out)} != {len(old)}+{n_new}"
    # 自检 2: date 严格升序无重复
    if not out["date"].is_monotonic_increasing or out["date"].duplicated().any():
        raise RuntimeError("写盘前校验失败: date 非严格升序或重复")
    assert list(out.columns) == CONTRACT_COLS
    if n_new:
        out.to_parquet(path, index=False)
    # 复读自检
    chk = pq.read_table(path).to_pandas()
    assert list(chk.columns) == CONTRACT_COLS
    assert len(chk) == len(out)
    chk_d = pd.to_datetime(chk["date"])
    assert chk_d.is_monotonic_increasing and not chk_d.duplicated().any()
    return n_new


# ---------------------------------------------------------------- 目录策略
def append_daily(path, rel, cutoff, interval):
    code = code_from_filename(path)
    old = load_old(path)
    old_max = old["date"].max()
    start = (old_max - timedelta(days=21)).strftime("%Y%m%d")
    raw = fetch_sina(sina_symbol(code), start, cutoff.strftime("%Y%m%d"))
    time.sleep(interval)
    overlap = raw[(raw["date"] <= old_max) & (raw["date"] >= old_max - timedelta(days=21))]
    if len(overlap):
        m = old.merge(overlap, on="date", suffixes=("_cur", "_new"))
        for c in ("open", "high", "low", "close"):
            if len(m):
                if float((m[f"{c}_cur"] - m[f"{c}_new"]).abs().median()) > 0.011:
                    raise RuntimeError(f"价格口径不一致({c}) median diff 过大")
    new = raw[raw["date"] > old_max].copy()
    new = new[new["close"].notna() & (new["close"] > 0) & new["open"].notna() &
              new["high"].notna() & new["low"].notna()].reset_index(drop=True)
    if len(new) == 0:
        ledger_append(rel, "append_rows", "rows=0")
        return 0
    # 单位探测
    vol_m = amt_m = turn_m = None
    if len(overlap):
        mo = old.merge(overlap, on="date", suffixes=("_cur", "_new"))
        vol_m = detect_multiplier(mo["volume_cur"].astype(float), mo["volume_new"].astype(float))
        amt_m = detect_multiplier(mo["amount_cur"].astype(float), mo["amount_new"].astype(float))
        turn_m = detect_multiplier(mo["turnover_cur"].astype(float), mo["turnover_new"].astype(float))
    if vol_m is None:
        raise RuntimeError("volume 单位无法探测(无重叠区或比值非 10^k)")
    new["volume"] = new["volume"].astype(float) * vol_m
    new["volume"] = cast_volume(old["volume"].dtype, new["volume"])
    for col, m in (("amount", amt_m), ("turnover", turn_m)):
        if m is None:
            if old[col].notna().any():
                raise RuntimeError(f"{col} 单位无法探测")
            new[col] = pd.NA
        else:
            new[col] = pd.to_numeric(new[col], errors="coerce") * m
            if col == "turnover":
                new[col] = new[col].round(decimals_of(old["turnover"]))
    closes = new["close"].to_numpy(dtype=float)
    highs = new["high"].to_numpy(dtype=float)
    lows = new["low"].to_numpy(dtype=float)
    prev = np.concatenate([[old["close"].iloc[-1]], closes])[:-1]
    pct_dec = decimals_of(old["pct_change"])
    chg_dec = decimals_of(old["change"])
    amp_dec = decimals_of(old["amplitude"])
    new["pct_change"] = [round((c / p - 1) * 100, pct_dec) if (p and p > 0) else None
                         for c, p in zip(closes, prev)]
    new["change"] = [round(c - p, chg_dec) if (p and p > 0) else None for c, p in zip(closes, prev)]
    new["amplitude"] = [round((h - l) / p * 100, amp_dec) if (p and p > 0) else None
                        for h, l, p in zip(highs, lows, prev)]
    new["adj_factor"] = 1.0 if old["adj_factor"].notna().any() else pd.NA
    new = new[CONTRACT_COLS]
    n = finalize_and_write(path, old, new, rel, old_max)
    ledger_append(rel, "append_rows",
                  f"rows={n},from={(old_max + timedelta(days=1)).date()},to={new['date'].max().date()}")
    return n


def aggregate_weekly(d):
    """契约 v1.2 周线聚合: 周五锚, date=周内最后交易日。返回含 anchor 列。"""
    d = d.copy()
    d["anchor"] = d["date"] + pd.to_timedelta((4 - d["date"].dt.dayofweek) % 7, unit="D")
    rows = []
    for a, g in d.groupby("anchor"):
        g = g.sort_values("date")
        rows.append(dict(anchor=a, date=g["date"].max(), open=float(g["open"].iloc[0]),
                         high=float(g["high"].max()), low=float(g["low"].min()),
                         close=float(g["close"].iloc[-1]), volume=float(g["volume"].sum()),
                         amount=float(pd.to_numeric(g["amount"], errors="coerce").sum()),
                         turnover=float(pd.to_numeric(g["turnover"], errors="coerce").sum())))
    return pd.DataFrame(rows)


def append_weekly(path, rel, cutoff, interval):
    code = code_from_filename(path)
    old = load_old(path)
    old_max = old["date"].max()
    start_dt = old_max - timedelta(days=40)
    start_dt -= timedelta(days=start_dt.weekday())  # 对齐周一, 保证首个聚合周完整
    raw = fetch_sina(sina_symbol(code), start_dt.strftime("%Y%m%d"), cutoff.strftime("%Y%m%d"))
    time.sleep(interval)
    if raw["close"].notna().any():
        raw = raw[raw["close"].notna() & (raw["close"] > 0) & raw["open"].notna()]
    agg = aggregate_weekly(raw) if len(raw) else pd.DataFrame(columns=["anchor", "date"])
    # 覆盖区: 与现库重叠的完整周（date<=old_max 且周一在拉取窗口内）
    ov = agg[(agg["date"] <= old_max)].merge(old, on="date", suffixes=("_new", "_cur"))
    vol_m = amt_m = turn_m = None
    if len(ov) >= 2:
        vol_m = detect_multiplier(ov["volume_cur"].astype(float), ov["volume_new"].astype(float))
        amt_m = detect_multiplier(ov["amount_cur"].astype(float), ov["amount_new"].astype(float))
        turn_m = detect_multiplier(ov["turnover_cur"].astype(float), ov["turnover_new"].astype(float))
        for c in ("open", "high", "low", "close"):
            if len(ov) and float((ov[f"{c}_cur"] - ov[f"{c}_new"]).abs().median()) > 0.011:
                raise RuntimeError(f"周线价格口径不一致({c})")
    new = agg[agg["date"] > old_max].copy().reset_index(drop=True)
    if len(new) == 0:
        ledger_append(rel, "append_rows", "rows=0")
        return 0
    if vol_m is None:
        raise RuntimeError("周线 volume 单位无法探测")
    new["volume"] = new["volume"].astype(float) * vol_m
    new["volume"] = cast_volume(old["volume"].dtype, new["volume"])
    for col, m in (("amount", amt_m), ("turnover", turn_m)):
        if m is None:
            if old[col].notna().any():
                raise RuntimeError(f"周线 {col} 单位无法探测")
            new[col] = pd.NA
        else:
            new[col] = pd.to_numeric(new[col], errors="coerce") * m
            if col == "turnover":
                new[col] = new[col].round(decimals_of(old["turnover"]))
    # 派生列: 相对上一根周 bar 收盘 — numpy 按位置赋值, 避免索引对齐错位
    closes = new["close"].to_numpy(dtype=float)
    highs = new["high"].to_numpy(dtype=float)
    lows = new["low"].to_numpy(dtype=float)
    prev = np.concatenate([[old["close"].iloc[-1]], closes])[:-1]
    pct_dec = decimals_of(old["pct_change"])
    chg_dec = decimals_of(old["change"])
    amp_dec = decimals_of(old["amplitude"])
    new["pct_change"] = [round((c / p - 1) * 100, pct_dec) if (p and p > 0) else None
                         for c, p in zip(closes, prev)]
    new["change"] = [round(c - p, chg_dec) if (p and p > 0) else None for c, p in zip(closes, prev)]
    new["amplitude"] = [round((h - l) / p * 100, amp_dec) if (p and p > 0) else None
                        for h, l, p in zip(highs, lows, prev)]
    new["adj_factor"] = 1.0 if old["adj_factor"].notna().any() else pd.NA
    new = new[CONTRACT_COLS]
    n = finalize_and_write(path, old, new, rel, old_max)
    ledger_append(rel, "append_rows",
                  f"rows={n},from={(old_max + timedelta(days=1)).date()},to={new['date'].max().date()}")
    return n


def append_stock(path, rel, cutoff, interval):
    code = code_from_filename(path)  # sh600000 / sz000002
    old = load_old(path)
    old_max = old["date"].max()
    raw = fetch_sina(code, (old_max - timedelta(days=10)).strftime("%Y%m%d"),
                     cutoff.strftime("%Y%m%d"))
    time.sleep(interval)
    new = raw[raw["date"] > old_max].copy().reset_index(drop=True)
    new = new[new["close"].notna() & (new["close"] > 0) & new["open"].notna()]
    if len(new) == 0:
        ledger_append(rel, "append_rows", "rows=0")
        return 0
    # 口径核对: 重叠区价格应一致(该目录文件历史止于 2026-03-13, 新浪历史可得)
    ol = raw[(raw["date"] <= old_max)].merge(old, on="date", suffixes=("_new", "_cur"))
    if len(ol):
        for c in ("open", "high", "low", "close"):
            if float((ol[f"{c}_cur"] - ol[f"{c}_new"]).abs().median()) > 0.011:
                raise RuntimeError(f"stock 价格口径不一致({c})")
    new["volume"] = cast_volume(old["volume"].dtype, new["volume"])
    for col in ("amount", "turnover", "pct_change", "change", "amplitude", "adj_factor"):
        new[col] = pd.NA  # 该目录文件这些列存量即全 NA, 保持一致
    new = new[CONTRACT_COLS]
    n = finalize_and_write(path, old, new, rel, old_max)
    ledger_append(rel, "append_rows",
                  f"rows={n},from={(old_max + timedelta(days=1)).date()},to={new['date'].max().date()}")
    return n


# ---------------------------------------------------------------- verify-only
def verify_only():
    n_ok = n_fail = 0
    fail_lines = []
    rebuild_files = set()
    if os.path.exists(LEDGER):
        with open(LEDGER, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("action") == "rebuild_from_daily":
                    rebuild_files.add(row["file"])
    for d in ("equity/daily", "equity/weekly", "stock"):
        files = sorted(glob.glob(os.path.join(ROOT, d, "*.parquet")))
        print(f"[verify] {d}: {len(files)} files")
        for path in files:
            rel = os.path.relpath(path, ROOT).replace("\\", "/")
            try:
                cur = pq.read_table(path).to_pandas()
                if list(cur.columns) != CONTRACT_COLS:
                    raise RuntimeError(f"列序不符: {list(cur.columns)}")
                cur["date"] = pd.to_datetime(cur["date"])
                if cur["date"].isna().any() or not cur["date"].is_monotonic_increasing \
                        or cur["date"].duplicated().any():
                    raise RuntimeError("date 非升序/重复/缺失")
                base_path = os.path.join(BASELINE_ROOT, rel)
                if os.path.exists(base_path):
                    base = pq.read_table(base_path).to_pandas()
                    base["date"] = pd.to_datetime(base["date"])
                    if rel in rebuild_files:
                        pass  # 重建文件行数/内容允许变化, 由台账+报告管
                    else:
                        if len(cur) < len(base):
                            raise RuntimeError(f"行数少于基线 {len(cur)}<{len(base)}")
                        if len(cur) > len(base):
                            c2 = cur[cur["date"] <= base["date"].max()].reset_index(drop=True)
                            if len(c2) != len(base) or not _frame_equal(c2, base):
                                raise RuntimeError("基线重叠区内容不一致(非重建文件)")
                n_ok += 1
            except Exception as e:  # noqa: BLE001
                n_fail += 1
                fail_lines.append(f"  FAIL {rel}: {e}")
    print(f"[verify] PASS={n_ok} FAIL={n_fail}")
    for l in fail_lines[:60]:
        print(l)
    return 0 if n_fail == 0 else 1


def _frame_equal(a, b):
    if list(a.columns) != list(b.columns) or len(a) != len(b):
        return False
    for c in a.columns:
        if c == "date":
            if not a[c].equals(b[c]):
                return False
        else:
            x, y = pd.to_numeric(a[c], errors="coerce"), pd.to_numeric(b[c], errors="coerce")
            if not ((x.fillna(-9e99) - y.fillna(-9e99)).abs() <= 1e-9).all():
                return False
    return True


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", default="daily,weekly,stock",
                    help="逗号分隔: daily,weekly,stock")
    ap.add_argument("--limit", type=int, default=0, help="每目录最多处理前 N 个文件(按文件名排序)")
    ap.add_argument("--codes", default="", help="只处理这些代码(逗号分隔)")
    ap.add_argument("--interval", type=float, default=0.7, help="请求间隔秒(>=0.5)")
    ap.add_argument("--cutoff", default="", help="写入截止日 YYYY-MM-DD(默认=最后已完成交易日)")
    ap.add_argument("--verify-only", action="store_true")
    args = ap.parse_args()

    if args.verify_only:
        sys.exit(verify_only())

    interval = max(args.interval, 0.5)
    cutoff = pd.Timestamp(args.cutoff) if args.cutoff else trading_cutoff()
    print(f"[update_equity] cutoff={cutoff.date()} interval={interval}s")
    dirs = [d.strip() for d in args.dirs.split(",") if d.strip()]
    want_codes = set(args.codes.split(",")) if args.codes else None
    strategies = {"daily": append_daily, "weekly": append_weekly, "stock": append_stock}

    for d in dirs:
        strat = strategies[d]
        subdir = {"daily": "equity/daily", "weekly": "equity/weekly", "stock": "stock"}[d]
        files = sorted(glob.glob(os.path.join(ROOT, subdir, "*.parquet")))
        if want_codes:
            files = [f for f in files if code_from_filename(f) in want_codes]
        if args.limit:
            files = files[: args.limit]
        print(f"[{d}] {len(files)} files")
        t0 = time.time()
        rows_sum = ok = 0
        for i, path in enumerate(files, 1):
            rel = os.path.relpath(path, ROOT).replace("\\", "/")
            try:
                n = strat(path, rel, cutoff, interval)
                rows_sum += n
                ok += 1
                if n or i % 25 == 0:
                    print(f"  [{i}/{len(files)}] {rel}: +{n}")
            except Exception as e:  # noqa: BLE001
                failures.append((rel, strat.__name__, str(e)[:160]))
                print(f"  [{i}/{len(files)}] {rel}: FAIL {str(e)[:120]}")
        print(f"[{d}] done: ok={ok}/{len(files)} new_rows={rows_sum} "
              f"elapsed={time.time()-t0:.0f}s fails={len(failures)}")

    print("\n=== 失败清单 ===")
    for rel, stage, err in failures:
        print(f"FAIL\t{rel}\t{stage}\t{err}")
    if not failures:
        print("(none)")


if __name__ == "__main__":
    main()
