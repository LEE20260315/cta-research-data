# -*- coding: utf-8 -*-
"""期货系数据治理（数据治理子代理 C2 · 2026-12-01）。

职责（对应任务书）：
  1. settle 回填
     - futures/continuous 中 settle 全 NA 的 9 个文件：用 akshare 期货主力连续
       接口 ak.futures_main_sina（对齐 legacy scripts/legacy/download_all.py 所用
       sina 源，已验证当前返回含 动态结算价 字段）重拉历史，仅回填 settle 列；
       源 settle 为 0/缺失/日期无覆盖的行保持 NA（不伪造）。
     - futures/weekly 36 个文件：按契约 v1.2 从同品种日线聚合周末日 settle
       （口径 = 该周 W-FRI 周期内最后一个非 NA 日线 settle，与既有 weekly
       OHLCV 的 W-FRI 聚合口径完全一致，已复核）；源日线亦 NA 的保持 NA。
  2. 价格存量违规清洗（规则 high_ge_max_oc / low_le_min_oc / high_ge_low）
     - 逐违规行（file,date,rule）从源重拉该品种覆盖该日期的历史段：
       源值能消除违规（新值满足 OHLC 约束且与现有其他列不冲突）→ 仅替换
       违规行对应字段（逐行定点替换，不改其他任何单元格）；
       源复现同样违规或源不可得 → 登记 reports/price_exceptions_20261201.csv
       （evidence=source_refetch_same / source_unavailable），数据不动。
  3. 终验：120 文件行数不变、date 范围不变；除登记的替换单元格外全部列
     与改前快照逐格一致；台账只追加（既有 253 条不改，字节级校验）；
     产出报告 reports/governance_futures_20261201.md。

范围约束：只写 futures/continuous/*.parquet、futures/weekly/*.parquet、
本脚本、reports/migration_futures_20261201.csv（只追加）、
reports/price_exceptions_20261201.csv（只追加）、reports/governance_futures_20261201.md。
不动 equity/、stock/、tests/、pipeline/、docs/、备份；不 git commit；不伪造数据。

用法：
  python scripts/govern_futures.py             # 全流程（含写盘）
  python scripts/govern_futures.py --dry-run   # 只探测与统计，不写任何文件
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

try:
    import akshare as ak
except Exception as e:  # pragma: no cover
    print(f"[FATAL] 需要 akshare: {e}")
    sys.exit(2)

ROOT = Path(__file__).resolve().parent.parent
CONT_DIR = ROOT / "futures" / "continuous"
WEEK_DIR = ROOT / "futures" / "weekly"
MIG_CSV = ROOT / "reports" / "migration_futures_20261201.csv"
EXC_CSV = ROOT / "reports" / "price_exceptions_20261201.csv"
REPORT_MD = ROOT / "reports" / "governance_futures_20261201.md"
LEDGER_BASELINE_RECORDS = 253  # 既有记录数（不含表头），追加前/后均需校验

SINA_START, SINA_END = "19900101", "20261212"

RULE_HIGH_GE_LOW = "high_ge_low"
RULE_HIGH_GE_MAX_OC = "high_ge_max_oc"
RULE_LOW_LE_MIN_OC = "low_le_min_oc"
ALL_RULES = (RULE_HIGH_GE_LOW, RULE_HIGH_GE_MAX_OC, RULE_LOW_LE_MIN_OC)
# 每条规则的候选修复字段（按优先级）：high_ge_low 先试 high，不行再试 low
RULE_CANDIDATE_FIELDS = {
    RULE_HIGH_GE_LOW: ("high", "low"),
    RULE_HIGH_GE_MAX_OC: ("high",),
    RULE_LOW_LE_MIN_OC: ("low",),
}


def log(msg: str) -> None:
    print(msg, flush=True)


def rel_of(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def symbol_of(path: Path) -> str:
    """CU_main_real / CU_main / CU_weekly / MA -> CU / MA"""
    stem = path.stem
    for suf in ("_main_real", "_main", "_weekly"):
        if stem.endswith(suf):
            return stem[: -len(suf)]
    return stem


def fmt_num(v) -> str:
    """数值输出：整数不带小数点，浮点保留原精度。"""
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "NA"
    f = float(v)
    if f == int(f) and abs(f) < 1e15:
        return str(int(f))
    return repr(f)


# ---------------------------------------------------------------------------
# sina 主力连续源（与 legacy download_all.py / redownload_real_futures.py 同源）
# ---------------------------------------------------------------------------
_SINA_CACHE: dict[str, pd.DataFrame | None] = {}


def fetch_sina_main(symbol: str) -> pd.DataFrame | None:
    """拉取 {symbol}0 主力连续全历史；失败重试 3 次；结果进程内缓存。"""
    if symbol in _SINA_CACHE:
        return _SINA_CACHE[symbol]
    ak_sym = symbol + "0"
    df = None
    err = None
    for attempt in range(1, 4):
        try:
            raw = ak.futures_main_sina(symbol=ak_sym, start_date=SINA_START, end_date=SINA_END)
            if raw is None or len(raw) == 0:
                raise ValueError("empty response")
            colmap = {"日期": "date", "开盘价": "open", "最高价": "high",
                      "最低价": "low", "收盘价": "close", "成交量": "volume",
                      "持仓量": "open_interest", "动态结算价": "settle"}
            raw = raw.rename(columns=colmap)
            missing = [c for c in ("date", "open", "high", "low", "close") if c not in raw.columns]
            if missing:
                raise ValueError(f"missing columns {missing}")
            for c in ("open", "high", "low", "close", "volume", "open_interest", "settle"):
                if c in raw.columns:
                    raw[c] = pd.to_numeric(raw[c], errors="coerce")
            raw["date"] = pd.to_datetime(raw["date"])
            df = raw.sort_values("date").drop_duplicates("date").reset_index(drop=True)
            break
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2)
    if df is None:
        log(f"    [源不可得] {ak_sym}: {str(err)[:80]}")
    _SINA_CACHE[symbol] = df
    time.sleep(0.8)  # 接口限速礼让
    return df


# ---------------------------------------------------------------------------
# 违规检测（与 pipeline/tests 的价格规则严格同义）
# ---------------------------------------------------------------------------
def detect_violations(df: pd.DataFrame) -> dict[int, list[str]]:
    """返回 {行号: [违反的规则...]}（0 基行号，date 升序即行序）。"""
    o = df["open"].to_numpy(dtype="float64")
    h = df["high"].to_numpy(dtype="float64")
    l = df["low"].to_numpy(dtype="float64")
    c = df["close"].to_numpy(dtype="float64")
    with np.errstate(invalid="ignore"):
        m1 = h < l
        m2 = h < np.maximum(o, c)
        m3 = l > np.minimum(o, c)
    m1 &= ~np.isnan(h) & ~np.isnan(l)
    m2 &= ~np.isnan(h) & ~np.isnan(o) & ~np.isnan(c)
    m3 &= ~np.isnan(l) & ~np.isnan(o) & ~np.isnan(c)
    out: dict[int, list[str]] = {}
    for i in np.flatnonzero(m1 | m2 | m3):
        rules = []
        if m1[i]:
            rules.append(RULE_HIGH_GE_LOW)
        if m2[i]:
            rules.append(RULE_HIGH_GE_MAX_OC)
        if m3[i]:
            rules.append(RULE_LOW_LE_MIN_OC)
        out[int(i)] = rules
    return out


def row_passes_all(o, h, l, c) -> bool:
    """整行（替换后）满足全部 OHLC 约束；NaN 视为不满足。"""
    vals = (o, h, l, c)
    if any(not np.isfinite(float(v)) for v in vals):
        return False
    o, h, l, c = (float(v) for v in vals)
    return (h >= l) and (h >= max(o, c)) and (l <= min(o, c))


# ---------------------------------------------------------------------------
# 阶段 1：continuous settle 回填（仅 settle 全 NA 的文件）
# ---------------------------------------------------------------------------
def settle_backfill_continuous(snap, expected, ledger, stats, dry):
    targets = sorted(rel for rel, df in snap.items()
                     if rel.startswith("futures/continuous/") and df["settle"].isna().all())
    log(f"\n=== 阶段1 continuous settle 回填：{len(targets)} 个 settle 全 NA 文件 ===")
    for rel in targets:
        sym = symbol_of(Path(rel))
        df = pd.read_parquet(ROOT / rel)  # 此阶段前该文件未被改过
        n_all = len(df)
        src = fetch_sina_main(sym)
        if src is None:
            ledger.append((rel, "settle", "settle", "backfill_settle",
                           f"source_unavailable（ak.futures_main_sina {sym}0 无返回/接口异常）；"
                           f"rows=0；保持NA行数={n_all}（不伪造）"))
            stats["settle_cont"][rel] = dict(source="unavailable", filled=0,
                                             kept_zero=0, kept_nodate=n_all,
                                             still_na=n_all, total=n_all)
            continue
        settle_arr = src["settle"].to_numpy(dtype="float64")
        srcmap = dict(zip(src["date"].to_numpy(), settle_arr))
        covered = bool(len(src)) and (src["settle"] > 0).any()
        si = list(df.columns).index("settle")
        filled = kept_zero = kept_nodate = 0
        for i in range(len(df)):
            if pd.notna(df.iat[i, si]):
                continue
            v = srcmap.get(df["date"].iloc[i])
            if v is None:
                kept_nodate += 1
            elif np.isfinite(v) and v > 0:
                df.iat[i, si] = float(v)
                expected.setdefault(rel, {})[(i, "settle")] = float(v)
                filled += 1
            else:
                kept_zero += 1
        still_na = int(df["settle"].isna().sum())
        src_min, src_max = src["date"].min().date(), src["date"].max().date()
        pos = src.loc[src["settle"] > 0, "date"]
        pos_min = pos.min().date() if len(pos) else "无正值"
        note = (f"rows={filled}；source=ak.futures_main_sina({sym}0)；"
                f"源settle覆盖={src_min}~{src_max}（正值起始={pos_min}）；"
                f"kept_na={still_na}（源settle为0/NA行={kept_zero}，源无该日期行={kept_nodate}）")
        ledger.append((rel, "settle", "settle", "backfill_settle", note))
        stats["settle_cont"][rel] = dict(source=f"sina:{sym}0", filled=filled,
                                         kept_zero=kept_zero, kept_nodate=kept_nodate,
                                         still_na=still_na, total=n_all)
        log(f"  {rel}: 源{'有' if covered else '无'}settle；回填 {filled} 行，"
            f"保持NA {still_na} 行（0/NA={kept_zero}, 无日期={kept_nodate}）")
        if filled and not dry:
            df.to_parquet(ROOT / rel, index=False)


# ---------------------------------------------------------------------------
# 阶段 2：weekly settle 聚合（自同品种日线，契约 v1.2）
# ---------------------------------------------------------------------------
def settle_aggregate_weekly(snap, expected, ledger, stats, dry):
    week_files = sorted(rel for rel in snap if rel.startswith("futures/weekly/"))
    log(f"\n=== 阶段2 weekly settle 聚合：{len(week_files)} 个文件 ===")
    for rel in week_files:
        sym = symbol_of(Path(rel))
        w = pd.read_parquet(ROOT / rel)
        dpath = ROOT / "futures" / "continuous" / f"{sym}_main.parquet"
        n_all = len(w)
        if not dpath.exists():
            ledger.append((rel, "settle", "settle", "aggregate_from_daily",
                           f"rows=0；source=缺失（无 {dpath.name}）；保持NA行数={n_all}"))
            stats["settle_week"][rel] = dict(source="no_daily", filled=0, still_na=n_all, total=n_all)
            log(f"  {rel}: 无对应日线文件，全部保持 NA")
            continue
        d = pd.read_parquet(dpath)  # 阶段1 后的最新日线（可能已回填 settle）
        s = pd.Series(d["settle"].to_numpy(dtype="float64"), index=pd.DatetimeIndex(d["date"]))
        agg = s.resample("W-FRI", label="right", closed="right").last()
        aggmap = dict(zip(agg.index.to_numpy(), agg.to_numpy()))
        si = list(w.columns).index("settle")
        filled = kept = 0
        for i in range(len(w)):
            if pd.notna(w.iat[i, si]):
                continue
            v = aggmap.get(w["date"].iloc[i])
            if v is not None and np.isfinite(v) and v > 0:
                w.iat[i, si] = float(v)
                expected.setdefault(rel, {})[(i, "settle")] = float(v)
                filled += 1
            else:
                kept += 1
        still_na = int(w["settle"].isna().sum())
        d_na_all = bool(d["settle"].isna().all())
        reason = "源日线settle全NA" if d_na_all else "对应周内日线settle亦NA/缺该周末日"
        note = (f"rows={filled}；source=futures/continuous/{sym}_main.parquet"
                f"（W-FRI 周期内最后一个非NA日线settle，与既有weekly聚合口径一致）；"
                f"kept_na={still_na}（{reason}）")
        ledger.append((rel, "settle", "settle", "aggregate_from_daily", note))
        stats["settle_week"][rel] = dict(source=f"continuous/{sym}_main", filled=filled,
                                         still_na=still_na, total=n_all)
        log(f"  {rel}: 聚合回填 {filled} 行，保持NA {still_na} 行（{reason}）")
        if filled and not dry:
            w.to_parquet(ROOT / rel, index=False)


# ---------------------------------------------------------------------------
# 阶段 3：价格存量违规清洗（逐行定点替换）
# ---------------------------------------------------------------------------
def _src_map_for(src: pd.DataFrame | None, is_weekly: bool):
    """构造源参照映射。

    continuous: date -> (open, high, low, close)。
    weekly: 周五标签 -> 源日线按 W-FRI（label=right, closed=right）聚合的
    (open=first, high=max, low=min, close=last)，与既有 weekly 文件的构造
    口径一致（已复核）；该周源无任何日线行时标签不出现（视为源不可得）。
    """
    if src is None:
        return None
    cols = src[["date", "open", "high", "low", "close"]]
    if not is_weekly:
        return {r.date: (r.open, r.high, r.low, r.close) for r in cols.itertuples()}
    agg = cols.set_index("date").resample("W-FRI", label="right", closed="right").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna(subset=["open"])
    return {r.Index: (r.open, r.high, r.low, r.close) for r in agg.itertuples()}


def price_fix(snap, expected, ledger, exc_rows, stats, dry):
    targets = []
    for rel, df0 in sorted(snap.items()):
        viol = detect_violations(df0)
        if viol:
            targets.append((rel, viol))
    log(f"\n=== 阶段3 价格违规清洗：{len(targets)} 个文件 ===")
    cache_src: dict[str, pd.DataFrame | None] = {}

    for rel, viol in targets:
        sym = symbol_of(Path(rel))
        is_weekly = rel.startswith("futures/weekly/")
        if sym not in cache_src:
            cache_src[sym] = fetch_sina_main(sym)
        src = cache_src[sym]
        srcmap = _src_map_for(src, is_weekly)
        df = pd.read_parquet(ROOT / rel)
        cols = {name: idx for idx, name in enumerate(df.columns)}
        fixed_rows = exc_same = exc_unavail = 0
        details = []

        for i, rules in sorted(viol.items()):
            date = df["date"].iloc[i]
            date_iso = pd.Timestamp(date).strftime("%Y-%m-%d")
            o = float(df.iat[i, cols["open"]])
            h = float(df.iat[i, cols["high"]])
            l = float(df.iat[i, cols["low"]])
            c = float(df.iat[i, cols["close"]])
            rec = srcmap.get(date) if srcmap is not None else None

            if rec is None:
                # 源接口不可得，或源无该日期行 → 数据不动，登记例外
                ev = "source_unavailable"
                for r in rules:
                    fld = RULE_CANDIDATE_FIELDS[r][0]
                    sv = "NA"
                    exc_rows.append((rel, date_iso, r, sv, ev))
                    details.append((date_iso, r, "excepted", "-", "-", ev))
                exc_unavail += 1
                continue

            so, sh, sl, sc = (float(x) for x in rec)
            sim = {"open": o, "high": h, "low": l, "close": c}
            accepted: dict[str, float] = {}
            resolved = True
            for r in ALL_RULES:
                if r not in rules:
                    continue
                if row_passes_all(sim["open"], sim["high"], sim["low"], sim["close"]):
                    # 前面字段的替换已顺带消除该规则（如 high 替换同时修复 high_ge_low）
                    continue
                fixed = False
                for fld in RULE_CANDIDATE_FIELDS[r]:
                    val = {"open": so, "high": sh, "low": sl, "close": sc}[fld]
                    old = sim[fld]
                    if not np.isfinite(val) or val <= 0:
                        continue  # 源该字段无有效值
                    if float(val) == old:
                        continue  # 源值与现值相同，替换无意义
                    trial = dict(sim)
                    trial[fld] = float(val)
                    if row_passes_all(trial["open"], trial["high"], trial["low"], trial["close"]):
                        accepted[fld] = float(val)
                        sim = trial
                        fixed = True
                        break
                if not fixed:
                    resolved = False
                    break

            if resolved and accepted:
                for fld, newv in accepted.items():
                    oldv = {"open": o, "high": h, "low": l, "close": c}[fld]
                    df.iat[i, cols[fld]] = newv
                    expected.setdefault(rel, {})[(i, fld)] = newv
                    for r in rules:
                        if fld in RULE_CANDIDATE_FIELDS[r]:
                            ledger.append((rel, fld, fld, "price_fix",
                                           f"rule={r}；date={date_iso}；from={fmt_num(oldv)}；"
                                           f"to={fmt_num(newv)}；evidence=source_refetch"
                                           f"(ak.futures_main_sina {sym}0)"))
                for r in rules:
                    fld = next(f for f in RULE_CANDIDATE_FIELDS[r] if f in accepted)
                    details.append((date_iso, r, "fixed", "-", fmt_num(accepted[fld]),
                                    "source_refetch"))
                fixed_rows += 1
            else:
                # 源复现同样违规（或源值无效）→ 整行不动，登记例外
                for r in rules:
                    fld = RULE_CANDIDATE_FIELDS[r][0]
                    raw_val = {"open": so, "high": sh, "low": sl, "close": sc}[fld]
                    sv = fmt_num(raw_val) if np.isfinite(raw_val) else "NA"
                    ev = "source_refetch_same" if np.isfinite(raw_val) and raw_val > 0 \
                        else "source_unavailable"
                    exc_rows.append((rel, date_iso, r, sv, ev))
                    details.append((date_iso, r, "excepted", sv, "-", ev))
                exc_same += 1

        stats["price"][rel] = dict(rows_total=len(viol), fixed_rows=fixed_rows,
                                   exc_same=exc_same, exc_unavail=exc_unavail,
                                   details=details)
        log(f"  {rel}: 违规行 {len(viol)} | 修复 {fixed_rows} | 例外(源复现) {exc_same} "
            f"| 例外(源不可得) {exc_unavail}")
        if fixed_rows and not dry:
            df.to_parquet(ROOT / rel, index=False)


# ---------------------------------------------------------------------------
# 阶段 4：终验
# ---------------------------------------------------------------------------
def verify(snap, expected, exc_rows, stats, dry=False):
    log("\n=== 阶段4 终验 ===" + ("（dry-run：未写盘，跳过逐格比对）" if dry else ""))
    issues = []
    remaining_viol = {}
    files = sorted(snap)
    assert len(files) == 120, f"文件数应为 120，实际 {len(files)}"

    for rel in files:
        df0 = snap[rel]
        df1 = pd.read_parquet(ROOT / rel)
        if len(df1) != len(df0):
            issues.append(f"{rel}: 行数 {len(df0)} -> {len(df1)}")
            continue
        if df0["date"].min() != df1["date"].min() or df0["date"].max() != df1["date"].max():
            issues.append(f"{rel}: date 范围改变")
        if [str(x) for x in df0.dtypes] != [str(x) for x in df1.dtypes]:
            issues.append(f"{rel}: dtype 改变 {df0.dtypes.to_dict()} -> {df1.dtypes.to_dict()}")
        # 逐格比对（dry-run 不写盘，跳过）
        if not dry:
            exp = expected.get(rel, {})
            actual = set()
            for col in df0.columns:
                a = df0[col].to_numpy()
                b = df1[col].to_numpy()
                if a.dtype.kind == "M":
                    a = a.astype("int64")
                    b = b.astype("int64")
                    diff = np.flatnonzero(a != b)
                elif a.dtype.kind == "f":
                    with np.errstate(invalid="ignore"):
                        neq = ~(a == b)
                        both_na = np.isnan(a) & np.isnan(b)
                    diff = np.flatnonzero(neq & ~both_na)
                else:
                    diff = np.flatnonzero(a != b)
                for i in diff:
                    actual.add((int(i), col))
            unexpected = actual - set(exp)
            if unexpected:
                issues.append(f"{rel}: 未登记的单元格差异 {sorted(unexpected)[:8]}")
            for (i, col), v in exp.items():
                got = df1[col].iloc[i]
                if not (pd.isna(v) and pd.isna(got)) and got != v:
                    issues.append(f"{rel}: 行{i}列{col} 期望 {v} 实际 {got}")
        # 残余违规
        rem = detect_violations(df1)
        if rem:
            for i, rules in rem.items():
                d = pd.Timestamp(df1["date"].iloc[i]).strftime("%Y-%m-%d")
                for r in rules:
                    remaining_viol.setdefault((rel, r), set()).add(d)

    # 残余违规必须被例外台账全量覆盖
    exc_keys = {}
    for (f, d, r, sv, ev) in exc_rows:
        exc_keys.setdefault((f, r), set()).add(d)
    uncovered = {k: v for k, v in remaining_viol.items() if not v <= exc_keys.get(k, set())}
    overcovered = {k: v - set(remaining_viol.get(k, set()))
                   for k, v in exc_keys.items() if k not in remaining_viol or
                   (v - set(remaining_viol.get(k, set())))}
    if uncovered:
        issues.append(f"例外台账未覆盖的残余违规: {list(uncovered.items())[:5]}")

    log(f"  文件数 120；行数/日期范围/dtype 校验: {'PASS' if not issues else 'FAIL'}")
    for msg in issues[:20]:
        log(f"    [FAIL] {msg}")
    n_fixed = sum(s["fixed_rows"] for s in stats["price"].values())
    n_rem = sum(len(v) for v in remaining_viol.values())
    log(f"  修复单元格 {sum(len(x) for x in expected.values())} 个；残余违规行(按规则条目) {n_rem} "
        f"→ 全部登记例外: {'PASS' if not uncovered else 'FAIL'}")
    if overcovered and all(not v for v in overcovered.values()):
        overcovered = {}
    if overcovered:
        log(f"    [提示] 例外条目多于残余违规（应为 0）: {list(overcovered.items())[:5]}")
        issues.append("例外台账存在未对应残余违规的多余条目")
    return issues, remaining_viol


# ---------------------------------------------------------------------------
# 台账与例外登记（只追加）
# ---------------------------------------------------------------------------
def append_ledger(ledger, dry):
    if not ledger:
        return []
    pre = MIG_CSV.read_bytes()
    lines = pre.decode("utf-8-sig").splitlines()
    n_before = len(lines) - 1  # 去表头
    assert n_before == LEDGER_BASELINE_RECORDS, \
        f"既有台账记录数应为 {LEDGER_BASELINE_RECORDS}，实际 {n_before}"
    if dry:
        return ledger
    with open(MIG_CSV, "a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\r\n")
        for row in ledger:
            w.writerow(row)
    post = MIG_CSV.read_bytes()
    assert post[: len(pre)] == pre, "台账前缀被改动（必须只追加）"
    log(f"\n台账追加 {len(ledger)} 条（既有 {n_before} 条字节级未动，总 {len(post.decode('utf-8-sig').splitlines()) - 1} 条）")
    return ledger


def append_exceptions(exc_rows, dry):
    """读-去重-追加（与股票系子代理共享文件，追加不覆盖，重试避免竞争）。

    rule 列写校验器的完整规则 id（price.high_ge_max_oc 等），
    使 pipeline 质量门能按 (file, rule, date) 行级命中并降级 EXCEPTED
    （tests/conftest.py 的 Violation.rule 即为 price.* 全名）。
    """
    if not exc_rows:
        return []
    header = ["file", "date", "rule", "source_value", "evidence"]
    out_rows = [(f, d, f"price.{r}", sv, ev) for (f, d, r, sv, ev) in exc_rows]
    for attempt in range(5):
        try:
            existing = set()
            if EXC_CSV.exists():
                with open(EXC_CSV, encoding="utf-8-sig", newline="") as fh:
                    for row in csv.reader(fh):
                        if len(row) >= 3 and row[0] != "file":
                            existing.add((row[0], row[1], row[2]))
            new_rows = [r for r in out_rows if (r[0], r[1], r[2]) not in existing]
            if not new_rows:
                log("\n例外台账：无新增（全部已登记）")
                return []
            if dry:
                return new_rows
            if not EXC_CSV.exists():
                with open(EXC_CSV, "a", encoding="utf-8", newline="") as fh:
                    csv.writer(fh, lineterminator="\r\n").writerow(header)
            with open(EXC_CSV, "a", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh, lineterminator="\r\n")
                for r in new_rows:
                    w.writerow(r)
            log(f"\n例外台账追加 {len(new_rows)} 条（共 {len(existing) + len(new_rows)} 条）")
            return new_rows
        except OSError as e:
            log(f"  [重试 {attempt + 1}/5] 例外台账写入冲突: {e}")
            time.sleep(1)
    raise RuntimeError("例外台账写入失败（重试耗尽）")


# ---------------------------------------------------------------------------
# 报告
# ---------------------------------------------------------------------------
def write_report(stats, ledger, exc_new, remaining_viol, verify_issues, dry):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    L = []
    L.append("# 期货系数据治理报告（settle 回填 · 价格存量违规清洗）")
    L.append("")
    L.append(f"- 执行时间：{ts}")
    L.append("- 执行脚本：`scripts/govern_futures.py`（`--dry-run` 可只探测）")
    L.append("- 权威契约：`docs/schema_contract.md` v1.2（5a 聚合规则与价格例外台账机制）")
    L.append("- 数据源：akshare `futures_main_sina`（新浪主力连续，与 legacy "
             "`scripts/legacy/download_all.py` 同源；已验证当前返回含 动态结算价 字段）")
    L.append("- 迁移台账：`reports/migration_futures_20261201.csv`（只追加，既有 253 条未改动，"
             f"本次追加 {len(ledger)} 条）")
    L.append("- 价格例外台账：`reports/price_exceptions_20261201.csv`（期货系条目，只追加，"
             f"本次追加 {len(exc_new)} 条）")
    L.append("")
    L.append("## 1. settle 回填（continuous，仅 settle 全 NA 文件）")
    L.append("")
    L.append("| 文件 | 源 | 回填行数 | 源0/NA保持 | 源无该日期保持 | 仍NA | 总行数 |")
    L.append("|---|---|---|---|---|---|---|")
    tot_f = tot_na = 0
    for rel, s in sorted(stats["settle_cont"].items()):
        L.append(f"| {rel} | {s['source']} | {s['filled']} | {s['kept_zero']} | "
                 f"{s['kept_nodate']} | {s['still_na']} | {s['total']} |")
        tot_f += s["filled"]
        tot_na += s["still_na"]
    L.append(f"| **合计** | | **{tot_f}** | | | **{tot_na}** | |")
    L.append("")
    L.append("说明：源（sina 动态结算价）对早期日期返回 0，视为缺失保持 NA（0 不是有效结算价，"
             "写入即伪造）；源接口不可得的品种（IO/SAH/SX 无新浪主力连续代码）整文件保持 NA。")
    L.append("")
    L.append("## 2. settle 聚合（weekly，契约 v1.2 aggregate_from_daily）")
    L.append("")
    L.append("口径：weekly 行的 settle = 同品种日线在该周 W-FRI 周期（周六~周五）内最后一个"
             "非 NA 的 settle。该口径与既有 weekly OHLCV 的聚合口径完全一致"
             "（已用 A/TF/SM/CF 四文件复核：重算 OHLCV 与现文件逐行相等）。")
    L.append("")
    L.append("| 文件 | 日线源 | 回填行数 | 仍NA | 总行数 |")
    L.append("|---|---|---|---|---|")
    tot_f = tot_na = 0
    for rel, s in sorted(stats["settle_week"].items()):
        L.append(f"| {rel} | {s['source']} | {s['filled']} | {s['still_na']} | {s['total']} |")
        tot_f += s["filled"]
        tot_na += s["still_na"]
    L.append(f"| **合计** | | **{tot_f}** | **{tot_na}** | |")
    L.append("")
    L.append("说明：日线的 settle 存量本身仅覆盖各品种 2026-03-16 起的上游切换窗口"
             "（历史行为 NA，非本轮任务范围），故 weekly 可聚合行数有限；"
             "IO_weekly 对应日线 settle 全 NA、RR_weekly 在阶段 1 回填后有据可聚；"
             "CFFEX 五品种（IF/IH/TF/TS/T）日线存量 settle 为 0 值而非有效结算价，"
             "聚合拒绝 0 值（0 不是有效结算价，写入即伪值），故对应 weekly 保持 NA。")
    L.append("")
    L.append("## 3. 价格存量违规处置")
    L.append("")
    cnt = {"fixed": 0, "same": 0, "unavail": 0}
    rule_stat = {r: {"fixed": 0, "same": 0, "unavail": 0} for r in ALL_RULES}
    for rel, s in sorted(stats["price"].items()):
        cnt["fixed"] += s["fixed_rows"]
        cnt["same"] += s["exc_same"]
        cnt["unavail"] += s["exc_unavail"]
        for (d, r, disp, sv, nv, ev) in s["details"]:
            key = {"fixed": "fixed", "excepted_source_refetch_same": "same",
                   "excepted_source_unavailable": "unavail"}.get(
                       f"excepted_{ev}" if disp == "excepted" else disp, None)
            if key:
                rule_stat[r][key] += 1
    L.append(f"- 违规行合计：{cnt['fixed'] + cnt['same'] + cnt['unavail']} 行"
             f"（continuous 35 文件 + weekly 6 文件）")
    L.append(f"- 修复（price_fix，逐行定点替换违规字段）：**{cnt['fixed']} 行**")
    L.append(f"- 例外（源复现同样违规 source_refetch_same）：{cnt['same']} 行")
    L.append(f"- 例外（源不可得 source_unavailable）：{cnt['unavail']} 行")
    L.append("")
    L.append("| 规则 | 修复 | 例外(源复现) | 例外(源不可得) |")
    L.append("|---|---|---|---|")
    for r in ALL_RULES:
        L.append(f"| {r} | {rule_stat[r]['fixed']} | {rule_stat[r]['same']} | {rule_stat[r]['unavail']} |")
    L.append("")
    L.append("处置判定：违规字段候选值取自源行同字段（high_ge_low 先试 high 再试 low）；"
             "替换须使整行满足全部 OHLC 约束（high>=low、high>=max(open,close)、"
             "low<=min(open,close)）才落地，否则整行不动并登记例外——不做部分修复，保证台账与数据一一对应。")
    L.append("")
    L.append("## 4. 终验")
    L.append("")
    ok = "PASS" if not verify_issues else "FAIL"
    L.append(f"- 120 文件行数不变 / date 范围不变 / dtype 不变：**{ok}**（120 文件逐文件核验）")
    L.append(f"- 逐格比对（改前内存快照 vs 终态磁盘）：除登记的替换单元格外全部一致：**{ok}**"
             + ("（dry-run 未写盘，本项仅在实际执行时核验）" if dry else ""))
    n_rem_entries = sum(len(v) for v in remaining_viol.values())
    L.append(f"- 残余价格违规 {n_rem_entries} 条（按 file+rule+date）→ 全部登记于例外台账，"
             f"质量门降级 EXCEPTED：**{'PASS' if not verify_issues else 'FAIL'}**")
    if verify_issues:
        L.append("- 终验问题清单：")
        for msg in verify_issues:
            L.append(f"  - {msg}")
    L.append("- 台账完整性：追加前后既有 253 条记录字节级一致（前缀 sha 校验）。")
    L.append("")
    L.append("## 5. 例外台账（本次登记条目）")
    L.append("")
    if exc_new:
        L.append("| file | date | rule | source_value | evidence |")
        L.append("|---|---|---|---|---|")
        for (f, d, r, sv, ev) in exc_new:
            L.append(f"| {f} | {d} | {r} | {sv} | {ev} |")
    else:
        L.append("（无）")
    L.append("")
    L.append("## 6. 逐条处置清单")
    L.append("")
    L.append("| 文件 | date | 规则 | 处置 | from | to | evidence |")
    L.append("|---|---|---|---|---|---|---|")
    for rel, s in sorted(stats["price"].items()):
        for (d, r, disp, sv, nv, ev) in s["details"]:
            L.append(f"| {rel} | {d} | {r} | {disp} | {sv} | {nv} | {ev} |")
    L.append("")
    L.append("## 7. 边界声明与存量披露")
    L.append("")
    L.append("- 只改动上述范围内的 parquet 的 settle 列与登记的违规单元格；未触碰 equity/、"
             "stock/、tests/、pipeline/、docs/、备份目录、futures/continuous_shfe_adj/。")
    L.append("- 未执行 git commit。")
    L.append("- settle 回填不改动行数与任何其他列；源 settle 为 0/NA 或源无该日期时保持 NA，不伪造。")
    L.append("- 存量披露（非本轮任务范围，未动数据）：① 64 个 continuous 部分覆盖文件的 settle "
             "仅覆盖 2026-03-16 起上游切换窗口（历史行 NA）；② CFFEX 七品种 "
             "IC/IF/IH/IM/TF/TL/TS/T 各 175 行 settle=0（非有效结算价，本应视为缺失）；"
             "③ JR/LC/LR/MA/PM/RI/RM/RS/TA/WH 等另有零星 settle=0 行。"
             "若后续立项清洗，应按本轮同原则从源重拉并仅回填有效值。")
    L.append("- 回滚方式：整文件回退备份 `D:/My project/cta_research/_backup_extend_20261201/pre_engineering_archive_20261201`；"
             "台账与例外文件只追加，回滚数据时保留台账可追溯。")
    L.append("")
    if not dry:
        REPORT_MD.write_text("\n".join(L), encoding="utf-8")
        log(f"\n报告已写入 {REPORT_MD}")
    else:
        log("\n[dry-run] 报告未写盘")


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="期货系数据治理（settle 回填 + 价格违规清洗）")
    ap.add_argument("--dry-run", action="store_true", help="只探测统计，不写任何文件")
    args = ap.parse_args()
    dry = args.dry_run

    t0 = time.time()
    log(f"=== 期货系数据治理开始（dry_run={dry}）===")

    # 改前快照（内存）
    snap: dict[str, pd.DataFrame] = {}
    for d in (CONT_DIR, WEEK_DIR):
        for f in sorted(d.glob("*.parquet")):
            snap[rel_of(f)] = pd.read_parquet(f).copy()
    assert len(snap) == 120, f"应为 120 个 parquet，实际 {len(snap)}"
    log(f"快照完成：{len(snap)} 个文件（continuous {sum(1 for r in snap if '/continuous/' in r)} + "
        f"weekly {sum(1 for r in snap if '/weekly/' in r)}）")

    expected: dict[str, dict] = {}
    ledger: list[tuple] = []
    exc_rows: list[tuple] = []
    stats = {"settle_cont": {}, "settle_week": {}, "price": {}}

    settle_backfill_continuous(snap, expected, ledger, stats, dry)
    settle_aggregate_weekly(snap, expected, ledger, stats, dry)
    price_fix(snap, expected, ledger, exc_rows, stats, dry)

    verify_issues, remaining_viol = verify(snap, expected, exc_rows, stats, dry)

    exc_new = append_exceptions(exc_rows, dry)
    append_ledger(ledger, dry)
    write_report(stats, ledger, exc_new, remaining_viol, verify_issues, dry)

    log(f"\n=== 完成（耗时 {time.time() - t0:.1f}s；dry_run={dry}）===")
    if verify_issues and not dry:
        sys.exit(1)


if __name__ == "__main__":
    main()
