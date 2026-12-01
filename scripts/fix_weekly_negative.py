#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_weekly_negative.py — equity/weekly 负价治理 (C1 接任, 2026-12-01)

背景（实测结论）:
  equity/weekly 57 文件存在 close<=0 共 17,385 行(1990s–2008 历史区)。
  根因: equity/weekly 存量为东财【前复权 qfq】口径(长期高分红股票 qfq 扣减分红后
  早期价格为负, 如 000001 1991 年 -2.73, 同日 equity/daily raw=49.00,
  adj_factor 恒 1.0), 负价是复权口径伪影而非数据丢失。
处置规则(按任务书, 逐行):
  - 同代码 equity/daily 同日 close 也 <=0 → 双源一致, 登记例外台账
    reports/price_exceptions_20261201.csv (rule=close_nonpositive, evidence=daily_same)
  - daily 同日 close >0 → 按契约 v1.2 聚合规则用日线重建该周 bar
    (台账 action=rebuild_from_daily; 重建行 OHLCV 为 raw 口径,
     派生列 pct_change/change/amplitude 在 raw 空间内按"上周最后一个交易日日线收盘"
     为基准计算, 不回改相邻 qfq 行 — 接缝已在报告声明)
  - daily 该日无数据(日线文件缺失或无此日期) → 无法核验亦无法有据重建,
    登记例外台账 (evidence=daily_date_missing), 保持原值
聚合规则(契约 v1.2): 周 bar = 窗口 (上一根周 bar 日期, 本 bar 日期] 内日线
  open=首日, high=max, low=min, close=末日, volume/amount/turnover=sum(min_count=1)。
单位: 重建前用"干净周"(close>0)逐一文件探测 volume/amount/turnover 的
  周线/日线聚合比值, 须为 10^k; volume 实测 49/49 文件=1.0;
  amount 1.0 或 100(元/100 口径), 探测失败→该列重建行置 NA 并记台账。
幂等: 只改 close<=0 且 daily>0 的行; 重跑无负价行则零写入。
"""
import csv
import json
import math
import os
import sys
from datetime import timedelta

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import update_equity as ue  # noqa: E402

EXC = os.path.join(ROOT, "reports", "price_exceptions_20261201.csv")
failures = []   # (file, stage, error)


def decimals_of(s, default=4):
    return ue.decimals_of(s, default)


def detect_ratio(a: pd.Series, b: pd.Series):
    """周线值/日线聚合值的 10^k 比值探测; 不足/非整次幂 → None。"""
    a, b = pd.to_numeric(a, errors="coerce"), pd.to_numeric(b, errors="coerce")
    m = a.notna() & b.notna() & (b != 0)
    if m.sum() < 2:
        return None
    r = float((a[m] / b[m]).median())
    if r <= 0:
        return None
    k = round(math.log10(r))
    if abs(math.log10(r) - k) > 0.15:
        return None
    return 10.0 ** k


def agg_daily_window(g: pd.DataFrame):
    """契约 v1.2: 单周窗口日线 → 周 bar(不含派生列)。空窗口返回 None。"""
    if len(g) == 0:
        return None
    return dict(open=float(g["open"].iloc[0]), high=float(g["high"].max()),
                low=float(g["low"].min()), close=float(g["close"].iloc[-1]),
                volume=float(pd.to_numeric(g["volume"], errors="coerce").sum(min_count=1)),
                amount=float(pd.to_numeric(g["amount"], errors="coerce").sum(min_count=1)),
                turnover=float(pd.to_numeric(g["turnover"], errors="coerce").sum(min_count=1)))


def process_file(rel, daily_path, log):
    fname = os.path.basename(rel)
    path = os.path.join(ROOT, rel)
    w = pq.read_table(path).to_pandas()
    if list(w.columns) != ue.CONTRACT_COLS:
        raise RuntimeError("列序不符契约")
    w["date"] = pd.to_datetime(w["date"])
    if not w["date"].is_monotonic_increasing or w["date"].duplicated().any():
        raise RuntimeError("存量 date 非严格升序/有重复")
    close_num = pd.to_numeric(w["close"], errors="coerce")
    neg_idx = w.index[close_num <= 0].tolist()
    if not neg_idx:
        return dict(status="no_negative", rebuilt=0, exc=0, exc_rows=[])

    # ---- 逐行分类
    has_daily = daily_path is not None
    d = None
    dmap = {}
    if has_daily:
        d = pq.read_table(daily_path, columns=["date", "open", "high", "low", "close",
                                               "volume", "amount", "turnover"]).to_pandas()
        d["date"] = pd.to_datetime(d["date"])
        d = d.sort_values("date").reset_index(drop=True)
        dmap = dict(zip(d["date"], pd.to_numeric(d["close"], errors="coerce")))
    rebuild_idx, exc_rows = [], []
    for i in neg_idx:
        dt = w.at[i, "date"]
        if not has_daily:
            exc_rows.append((dt, float(close_num[i]), "daily_date_missing"))
        else:
            dc = dmap.get(dt)
            if dc is None or pd.isna(dc):
                exc_rows.append((dt, float(close_num[i]), "daily_date_missing"))
            elif dc <= 0:
                exc_rows.append((dt, float(close_num[i]), "daily_same"))
            else:
                rebuild_idx.append(i)
    stats = dict(exc_daily_same=sum(1 for *_ , e in exc_rows if e == "daily_same"),
                 exc_daily_missing=sum(1 for *_, e in exc_rows if e == "daily_date_missing"),
                 to_rebuild=len(rebuild_idx))
    if not rebuild_idx:
        return dict(status="exception_only", rebuilt=0, exc=len(exc_rows),
                    exc_rows=[(rel, dt, v, e) for dt, v, e in exc_rows], **stats)

    # ---- 单位探测(干净周: close>0 且窗口内有日线; 取负价区间前后各 1 年)
    span_lo, span_hi = w.loc[rebuild_idx, "date"].min(), w.loc[rebuild_idx, "date"].max()
    lo, hi = span_lo - pd.Timedelta(days=365), span_hi + pd.Timedelta(days=365)
    wd = w[(w["date"] >= lo) & (w["date"] <= hi) & (pd.to_numeric(w["close"], errors="coerce") > 0)]
    clean, dates = [], wd["date"].tolist()
    for k, r in enumerate(wd.itertuples()):
        prev = dates[k - 1] if k > 0 else pd.Timestamp("1900-01-01")
        g = d[(d["date"] > prev) & (d["date"] <= r.date)]
        bar = agg_daily_window(g)
        if bar:
            clean.append(dict(date=r.date, **bar))
    if len(clean) < 2:
        raise RuntimeError(f"干净周不足({len(clean)}), 无法探测单位, 放弃重建")
    cl = pd.DataFrame(clean).merge(
        w[["date", "volume", "amount", "turnover"]], on="date", suffixes=("_a", "_w"))
    vol_m = detect_ratio(cl["volume_w"], cl["volume_a"])
    if vol_m != 1.0:
        raise RuntimeError(f"volume 比值非 1.0(={vol_m}), 口径存疑, 放弃重建")
    amt_m = detect_ratio(cl["amount_w"], cl["amount_a"])
    turn_m = detect_ratio(cl["turnover_w"], cl["turnover_a"])
    amt_unit = "NA" if amt_m is None else ("x100" if amt_m == 100 else "x1")
    turn_unit = "NA" if turn_m is None else "x1"

    # ---- 重建(按连续 run)
    d_dates = d["date"].to_numpy()
    d_close = pd.to_numeric(d["close"], errors="coerce").to_numpy(dtype=float)
    pct_dec = decimals_of(w["pct_change"])
    chg_dec = decimals_of(w["change"])
    amp_dec = decimals_of(w["amplitude"])
    adj_all_na = not w["adj_factor"].notna().any()
    w = w.copy()
    for col in ("open", "high", "low", "close", "volume", "amount", "turnover",
                "pct_change", "change", "amplitude", "adj_factor"):
        w[col] = pd.to_numeric(w[col], errors="coerce")
    orig = w.copy(deep=True)
    runs = np.split(np.array(rebuild_idx),
                    np.where(np.diff(np.array(rebuild_idx)) > 1)[0] + 1)
    rebuilt = 0
    for run in runs:
        for i in run:
            bar_date = w.at[i, "date"]
            prev_bar = w.at[i - 1, "date"] if i > 0 else pd.Timestamp("1900-01-01")
            g = d[(d["date"] > prev_bar) & (d["date"] <= bar_date)]
            bar = agg_daily_window(g)
            if bar is None or pd.isna(bar["close"]) or bar["close"] <= 0:
                raise RuntimeError(f"{fname} 第{i}行重建窗口无有效日线")
            # 派生列: raw 空间, prev=窗口前最后一个交易日日线收盘
            j = np.searchsorted(d_dates, np.datetime64(g["date"].iloc[0], "ns")) - 1
            prev_close = float(d_close[j]) if j >= 0 and not pd.isna(d_close[j]) else None
            c, h, l = bar["close"], bar["high"], bar["low"]
            w.at[i, "open"] = bar["open"]
            w.at[i, "high"] = h
            w.at[i, "low"] = l
            w.at[i, "close"] = c
            v = bar["volume"]
            w.at[i, "volume"] = None if pd.isna(v) else v * vol_m
            w.at[i, "amount"] = None if (amt_m is None or pd.isna(bar["amount"])) \
                else bar["amount"] * amt_m
            w.at[i, "turnover"] = None if (turn_m is None or pd.isna(bar["turnover"])) \
                else round(bar["turnover"] * turn_m, decimals_of(orig["turnover"]))
            w.at[i, "pct_change"] = round((c / prev_close - 1) * 100, pct_dec) if prev_close else None
            w.at[i, "change"] = round(c - prev_close, chg_dec) if prev_close else None
            w.at[i, "amplitude"] = round((h - l) / prev_close * 100, amp_dec) if prev_close else None
            w.at[i, "adj_factor"] = None if adj_all_na else 1.0
            rebuilt += 1
        # run 后首行(若非重建行)不动: 保持其 qfq 口径自洽, 接缝在报告声明

    # ---- 校验: 行数/日期不变; 仅目标行变化; 重建行 close>0
    assert len(w) == len(orig) and w["date"].equals(orig["date"])
    mask = pd.Series(False, index=w.index)
    mask[rebuild_idx] = True
    for col in ue.CONTRACT_COLS[1:]:
        a, b = orig[col], w[col]
        a = pd.to_numeric(a, errors="coerce") if col != "date" else a
        b = pd.to_numeric(b, errors="coerce") if col != "date" else b
        diff = ((a.fillna(-9e99) - b.fillna(-9e99)).abs() > 1e-9)
        assert not diff[~mask].any(), f"{fname} 非目标行被改动: {col}"
    assert (w.loc[mask, "close"] > 0).all(), "重建行存在 close<=0"
    assert not w.loc[mask, ["open", "high", "low", "close"]].isna().any().any()
    assert w["date"].is_monotonic_increasing and not w["date"].duplicated().any()
    assert list(w.columns) == ue.CONTRACT_COLS

    out = w[ue.CONTRACT_COLS]  # date 保持 datetime64[ns] 直接写盘
    out.to_parquet(path, index=False)
    # 复读自检
    chk = pq.read_table(path).to_pandas()
    assert list(chk.columns) == ue.CONTRACT_COLS and len(chk) == len(orig)
    chk["date"] = pd.to_datetime(chk["date"])
    assert chk["date"].equals(orig["date"])
    assert (pd.to_numeric(chk.loc[mask, "close"], errors="coerce") > 0).all()

    span = f"{span_lo.date()}..{span_hi.date()}"
    ue.ledger_append(rel, "rebuild_from_daily",
                     f"rows={rebuilt},span={span},derived=raw_from_daily,"
                     f"amount_unit={amt_unit},turnover_unit={turn_unit},"
                     f"exc_daily_same={stats['exc_daily_same']},"
                     f"exc_daily_missing={stats['exc_daily_missing']}")
    return dict(status="rebuilt", rebuilt=rebuilt, exc=len(exc_rows),
                exc_rows=[(rel, dt, v, e) for dt, v, e in exc_rows], **stats)


def append_exceptions(exc_rows):
    if not exc_rows:
        return 0
    os.makedirs(os.path.dirname(EXC), exist_ok=True)
    # 幂等: 跳过已登记的 (file,date,rule) 条目, 避免重跑重复追加
    existing = set()
    if os.path.exists(EXC):
        with open(EXC, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                existing.add((row["file"], row["date"], row["rule"]))
    n = 0
    with open(EXC, "a", newline="", encoding="utf-8") as f:
        wcsv = csv.writer(f)
        if not existing:
            wcsv.writerow(["file", "date", "rule", "source_value", "evidence"])
        for rel, dt, val, ev in exc_rows:
            key = (rel, str(dt.date()), "close_nonpositive")
            if key in existing:
                continue
            wcsv.writerow([rel, str(dt.date()), "close_nonpositive", val, ev])
            existing.add(key)
            n += 1
    return n


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 个含负价文件(试跑)")
    ap.add_argument("--codes", default="", help="只处理这些代码(逗号分隔)")
    args = ap.parse_args()
    weekly = sorted(p for p in os.listdir(os.path.join(ROOT, "equity", "weekly"))
                    if p.endswith(".parquet"))
    if args.codes:
        want = {c.strip() for c in args.codes.split(",") if c.strip()}
        weekly = [p for p in weekly if p.split("_")[0] in want]
    if args.limit:
        weekly = weekly[: args.limit]
    log = []
    all_exc = []
    for p in weekly:
        rel = f"equity/weekly/{p}"
        code = p.split("_")[0]
        daily_path = os.path.join(ROOT, "equity", "daily", f"{code}_daily.parquet")
        try:
            r = process_file(rel, daily_path if os.path.exists(daily_path) else None, log)
            r["file"] = rel
            log.append(r)
            all_exc.extend(r["exc_rows"])
            print(f"{rel}: {r['status']} rebuilt={r['rebuilt']} exc={r['exc']}")
        except Exception as e:  # noqa: BLE001
            failures.append((rel, "process", str(e)[:160]))
            print(f"{rel}: FAIL {str(e)[:120]}")
    n_exc = append_exceptions(all_exc)
    print(f"\nlog files={len(log)} exceptions_appended={n_exc} failures={len(failures)}")
    for rel, stage, err in failures:
        print(f"FAIL\t{rel}\t{stage}\t{err}")
    json.dump(log, open(os.path.join(os.path.dirname(__file__), "_neg_fix_log.json"), "w"),
              default=str, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

