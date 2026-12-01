#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fill_missing_equity.py — C1 交接收尾: 只补台账中尚无 append 记录的目标文件 (C1 接任, 2026-12-01)

目标 550 = equity/daily 98 停更 + equity/weekly 148 + stock 304。
前任已写 842 条 append 记录覆盖 836 文件; 本脚本处理剩余缺口(清点见
scripts/_missing_452.json, 由先行的清点步骤生成; 台账只追加)。

取数/口径完全沿用 scripts/update_equity.py 的已验证结论:
  - 新浪 stock_zh_a_daily 不复权 raw, 重叠区价格逐文件核对(中位差<=0.011)
  - volume/amount/turnover 单位按重叠区中位比值探测 10^k
  - 派生列 pct_change/change/amplitude 按 raw 收盘价推导
  - 周线按契约 v1.2 聚合(周五锚, date=周内最后交易日)

新增: 新浪 getAmountBySymbol(流通股本, 仅 turnover 用)对部分代码返回空,
导致 ak.stock_zh_a_daily 整体抛 JSONDecodeError(实测 sz000016/sz000961 等)。
回退路径 fetch_sina_kline: 复用 akshare 同一 klc_kl.js K线端点(价格/量/额与
标准路径同源), turnover 置 NA 并在台账 note 标记 turnover=NA(amount_src_missing)。
源历史本身就止于过去某日(如 sz000961 止 2024-05-08, 与库内 old_max 一致, 疑停牌)
→ rows=0 如实登记, 不伪造。源数据终点早于 cutoff 时 note 记 to=<源终点>(source_end)。

用法:
  python scripts/fill_missing_equity.py --dirs daily --limit 3   # 抽样验证
  python scripts/fill_missing_equity.py                          # 全部缺口
"""
import argparse
import json
import os
import sys
import time
from datetime import timedelta

import pandas as pd
import py_mini_racer
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import update_equity as ue  # noqa: E402

from akshare.stock.cons import zh_sina_a_stock_hist_url  # noqa: E402
from akshare.stock.stock_zh_a_sina import hk_js_decode  # noqa: E402

MISSING_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_missing_452.json")
failures = []  # (file, stage, error)


# ---------------------------------------------------------------- 回退取数
def fetch_sina_kline(sym, start, end):
    """新浪 K线端点(klc_kl.js, 与 stock_zh_a_daily 同源), 无流通股本→turnover=NA。"""
    last = None
    for attempt in range(3):
        try:
            r = requests.get(zh_sina_a_stock_hist_url.format(sym), timeout=30)
            r.raise_for_status()
            js = py_mini_racer.MiniRacer()
            js.eval(hk_js_decode)
            dl = js.call("d", r.text.split("=")[1].split(";")[0].replace('"', ""))
            df = pd.DataFrame(dl)
            df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None).dt.normalize()
            cols = ["date", "open", "high", "low", "close", "volume", "amount", "turnover"]
            for c in ["open", "high", "low", "close", "volume", "amount"]:
                df[c] = pd.to_numeric(df[c], errors="coerce")
            df["turnover"] = pd.NA
            df = df[cols].sort_values("date").reset_index(drop=True)
            return df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 + attempt * 3)
    raise RuntimeError(f"sina kline {sym}: {type(last).__name__}: {str(last)[:120]}")


def _turnover_na(col, old, new):
    new[col] = pd.NA


# ---------------------------------------------------------------- 三条回退 append
def append_daily_fallback(path, rel, cutoff, interval):
    code = ue.code_from_filename(path)
    old = ue.load_old(path)
    old_max = old["date"].max()
    raw = fetch_sina_kline(ue.sina_symbol(code),
                           (old_max - timedelta(days=21)).strftime("%Y%m%d"),
                           cutoff.strftime("%Y%m%d"))
    time.sleep(interval)
    overlap = raw[(raw["date"] <= old_max) & (raw["date"] >= old_max - timedelta(days=21))]
    if len(overlap):
        m = old.merge(overlap, on="date", suffixes=("_cur", "_new"))
        for c in ("open", "high", "low", "close"):
            if len(m) and float((m[f"{c}_cur"] - m[f"{c}_new"]).abs().median()) > 0.011:
                raise RuntimeError(f"价格口径不一致({c})")
    new = raw[raw["date"] > old_max].copy()
    new = new[new["close"].notna() & (new["close"] > 0) & new["open"].notna() &
              new["high"].notna() & new["low"].notna()].reset_index(drop=True)
    if len(new) == 0:
        ue.ledger_append(rel, "append_rows", f"rows=0,source_end={raw['date'].max().date()}")
        return 0
    vol_m = amt_m = None
    if len(overlap):
        mo = old.merge(overlap, on="date", suffixes=("_cur", "_new"))
        vol_m = ue.detect_multiplier(mo["volume_cur"].astype(float), mo["volume_new"].astype(float))
        amt_m = ue.detect_multiplier(mo["amount_cur"].astype(float), mo["amount_new"].astype(float))
    if vol_m is None:
        raise RuntimeError("volume 单位无法探测")
    new["volume"] = new["volume"].astype(float) * vol_m
    new["volume"] = ue.cast_volume(old["volume"].dtype, new["volume"])
    if amt_m is None:
        if old["amount"].notna().any():
            raise RuntimeError("amount 单位无法探测")
        new["amount"] = pd.NA
    else:
        new["amount"] = pd.to_numeric(new["amount"], errors="coerce") * amt_m
    closes = new["close"].to_numpy(dtype=float)
    highs = new["high"].to_numpy(dtype=float)
    lows = new["low"].to_numpy(dtype=float)
    prev = ue.np.concatenate([[old["close"].iloc[-1]], closes])[:-1]
    new["pct_change"] = [round((c / p - 1) * 100, ue.decimals_of(old["pct_change"]))
                         if (p and p > 0) else None for c, p in zip(closes, prev)]
    new["change"] = [round(c - p, ue.decimals_of(old["change"])) if (p and p > 0) else None
                     for c, p in zip(closes, prev)]
    new["amplitude"] = [round((h - l) / p * 100, ue.decimals_of(old["amplitude"]))
                        if (p and p > 0) else None
                        for h, l, p in zip(highs, lows, prev)]
    new["turnover"] = pd.NA  # 流通股本源缺失, 不伪造 (daily 回退)
    new["adj_factor"] = 1.0 if old["adj_factor"].notna().any() else pd.NA
    new = new[ue.CONTRACT_COLS]
    n = ue.finalize_and_write(path, old, new, rel, old_max)
    ue.ledger_append(rel, "append_rows",
                     f"rows={n},from={(old_max + timedelta(days=1)).date()},"
                     f"to={new['date'].max().date()},turnover=NA(amount_src_missing)")
    return n


def append_weekly_fallback(path, rel, cutoff, interval):
    code = ue.code_from_filename(path)
    old = ue.load_old(path)
    old_max = old["date"].max()
    start_dt = old_max - timedelta(days=40)
    start_dt -= timedelta(days=start_dt.weekday())
    raw = fetch_sina_kline(ue.sina_symbol(code), start_dt.strftime("%Y%m%d"),
                           cutoff.strftime("%Y%m%d"))
    time.sleep(interval)
    if raw["close"].notna().any():
        raw = raw[raw["close"].notna() & (raw["close"] > 0) & raw["open"].notna()]
    agg = ue.aggregate_weekly(raw) if len(raw) else pd.DataFrame(columns=["anchor", "date"])
    ov = agg[(agg["date"] <= old_max)].merge(old, on="date", suffixes=("_new", "_cur"))
    vol_m = amt_m = None
    if len(ov) >= 2:
        vol_m = ue.detect_multiplier(ov["volume_cur"].astype(float), ov["volume_new"].astype(float))
        amt_m = ue.detect_multiplier(ov["amount_cur"].astype(float), ov["amount_new"].astype(float))
        for c in ("open", "high", "low", "close"):
            if len(ov) and float((ov[f"{c}_cur"] - ov[f"{c}_new"]).abs().median()) > 0.011:
                raise RuntimeError(f"周线价格口径不一致({c})")
    new = agg[agg["date"] > old_max].copy().reset_index(drop=True)
    if len(new) == 0:
        ue.ledger_append(rel, "append_rows", f"rows=0,source_end={raw['date'].max().date() if len(raw) else 'NA'}")
        return 0
    if vol_m is None:
        raise RuntimeError("周线 volume 单位无法探测")
    new["volume"] = new["volume"].astype(float) * vol_m
    new["volume"] = ue.cast_volume(old["volume"].dtype, new["volume"])
    if amt_m is None:
        if old["amount"].notna().any():
            raise RuntimeError("周线 amount 单位无法探测")
        new["amount"] = pd.NA
    else:
        new["amount"] = pd.to_numeric(new["amount"], errors="coerce") * amt_m
    closes = new["close"].to_numpy(dtype=float)
    highs = new["high"].to_numpy(dtype=float)
    lows = new["low"].to_numpy(dtype=float)
    prev = ue.np.concatenate([[old["close"].iloc[-1]], closes])[:-1]
    new["pct_change"] = [round((c / p - 1) * 100, ue.decimals_of(old["pct_change"]))
                         if (p and p > 0) else None for c, p in zip(closes, prev)]
    new["change"] = [round(c - p, ue.decimals_of(old["change"])) if (p and p > 0) else None
                     for c, p in zip(closes, prev)]
    new["amplitude"] = [round((h - l) / p * 100, ue.decimals_of(old["amplitude"]))
                        if (p and p > 0) else None
                        for h, l, p in zip(highs, lows, prev)]
    new["turnover"] = pd.NA
    new["adj_factor"] = 1.0 if old["adj_factor"].notna().any() else pd.NA
    new = new[ue.CONTRACT_COLS]
    n = ue.finalize_and_write(path, old, new, rel, old_max)
    ue.ledger_append(rel, "append_rows",
                     f"rows={n},from={(old_max + timedelta(days=1)).date()},"
                     f"to={new['date'].max().date()},turnover=NA(amount_src_missing)")
    return n


def append_stock_fallback(path, rel, cutoff, interval):
    old = ue.load_old(path)
    old_max = old["date"].max()
    raw = fetch_sina_kline(ue.code_from_filename(path),
                           (old_max - timedelta(days=10)).strftime("%Y%m%d"),
                           cutoff.strftime("%Y%m%d"))
    time.sleep(interval)
    new = raw[raw["date"] > old_max].copy().reset_index(drop=True)
    new = new[new["close"].notna() & (new["close"] > 0) & new["open"].notna()]
    if len(new) == 0:
        ue.ledger_append(rel, "append_rows", f"rows=0,source_end={raw['date'].max().date() if len(raw) else 'NA'}")
        return 0
    ol = raw[(raw["date"] <= old_max)].merge(old, on="date", suffixes=("_new", "_cur"))
    if len(ol):
        for c in ("open", "high", "low", "close"):
            if float((ol[f"{c}_cur"] - ol[f"{c}_new"]).abs().median()) > 0.011:
                raise RuntimeError(f"stock 价格口径不一致({c})")
    new["volume"] = ue.cast_volume(old["volume"].dtype, new["volume"])
    for col in ("amount", "turnover", "pct_change", "change", "amplitude", "adj_factor"):
        new[col] = pd.NA
    new = new[ue.CONTRACT_COLS]
    n = ue.finalize_and_write(path, old, new, rel, old_max)
    ue.ledger_append(rel, "append_rows",
                     f"rows={n},from={(old_max + timedelta(days=1)).date()},to={new['date'].max().date()}")
    return n


# ---------------------------------------------------------------- 驱动
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", default="daily,weekly,stock")
    ap.add_argument("--limit", type=int, default=0, help="每目录最多处理前 N 个缺口文件")
    ap.add_argument("--interval", type=float, default=0.7)
    ap.add_argument("--cutoff", default="")
    args = ap.parse_args()
    interval = max(args.interval, 0.5)
    cutoff = pd.Timestamp(args.cutoff) if args.cutoff else ue.trading_cutoff()
    missing = json.load(open(MISSING_JSON, encoding="utf-8"))
    print(f"[fill] cutoff={cutoff.date()} interval={interval}s "
          f"missing={ {k: len(v) for k, v in missing.items()} }")
    strategies = {
        "daily": (ue.append_daily, append_daily_fallback),
        "weekly": (ue.append_weekly, append_weekly_fallback),
        "stock": (ue.append_stock, append_stock_fallback),
    }
    root = ue.ROOT
    for d in args.dirs.split(","):
        d = d.strip()
        if not d:
            continue
        std, fb = strategies[d]
        files = missing.get(d, [])
        if args.limit:
            files = files[: args.limit]
        print(f"[{d}] {len(files)} 缺口文件")
        t0, rows_sum, ok = time.time(), 0, 0
        for i, rel in enumerate(files, 1):
            path = os.path.join(root, rel)
            try:
                n = std(path, rel, cutoff, interval)
                tag = ""
            except Exception as e1:  # noqa: BLE001
                if "JSONDecodeError" not in repr(e1) and "sina fetch" not in str(e1):
                    failures.append((rel, "std", str(e1)[:160]))
                    print(f"  [{i}/{len(files)}] {rel}: FAIL {str(e1)[:120]}")
                    continue
                try:  # 流通股本端点缺失 → K线回退, turnover=NA
                    n = fb(path, rel, cutoff, interval)
                    tag = "(fallback)"
                except Exception as e2:  # noqa: BLE001
                    failures.append((rel, "fallback", str(e2)[:160]))
                    print(f"  [{i}/{len(files)}] {rel}: FAIL-fb {str(e2)[:120]}")
                    continue
            rows_sum += n
            ok += 1
            if n or i % 25 == 0:
                print(f"  [{i}/{len(files)}] {rel}: +{n}{tag}")
        print(f"[{d}] done: ok={ok}/{len(files)} new_rows={rows_sum} "
              f"elapsed={time.time()-t0:.0f}s fails={len(failures)}")
    print("\n=== 失败清单 ===")
    for rel, stage, err in failures:
        print(f"FAIL\t{rel}\t{stage}\t{err}")
    if not failures:
        print("(none)")


if __name__ == "__main__":
    main()
