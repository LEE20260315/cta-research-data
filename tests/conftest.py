# -*- coding: utf-8 -*-
"""数据质量校验：共享规则引擎 + pytest fixtures。

设计约定
--------
1. 期望列序在下方 CONTRACT 中**硬编码**（与 docs/schema_contract.md 一字不差），
   绝不从数据动态推断期望 schema——否则数据坏了契约也跟着坏，校验失去守门意义。
2. 本文件是 tests/test_data_quality.py 与 pipeline/run_checks.py 共用的**唯一**
   规则实现：规则只在这里维护一份，测试与 CLI 入口都调用这里的纯函数，
   避免两处逻辑漂移。
3. 校验器对 parquet **只读**（绝不写库）。所有违规以 Violation 返回，
   detail 携带 文件 + 行号(0 基) + 日期 + 数值，保证可定位。
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# ---------------------------------------------------------------------------
# 1. schema 契约（硬编码；来源：docs/schema_contract.md v1.0 · 2026-12-01）
# ---------------------------------------------------------------------------
# 期货标准列（顺序固定，一字不差）
FUTURES_COLUMNS = [
    "date", "open", "high", "low", "close",
    "volume", "open_interest", "settle",
]
# 股票标准列（顺序固定，一字不差）
EQUITY_COLUMNS = [
    "date", "open", "high", "low", "close", "volume",
    "amount", "turnover", "pct_change", "change", "amplitude", "adj_factor",
]

# 目录 → 契约列序。
# 说明：docs/schema_contract.md 的期货契约还覆盖 futures/continuous_shfe_adj，
# 但按本任务约定这里只登记以下 5 个契约目录；如需扩展加一行即可。
CONTRACT: dict[str, list[str]] = {
    "futures/continuous": FUTURES_COLUMNS,
    "futures/weekly": FUTURES_COLUMNS,
    "equity/daily": EQUITY_COLUMNS,
    "equity/weekly": EQUITY_COLUMNS,
    "stock": EQUITY_COLUMNS,
}

# 价格合理性检查所需列（date 仅用于违规定位）
PRICE_CHECK_COLUMNS = ["date", "open", "high", "low", "close", "volume"]

# 跨品种日历对齐参数（WARN 级）
LIQUID_FUTURES_SYMBOLS = ["AG", "AL", "RB", "CU", "M", "TA"]  # 存在者才检查
CALENDAR_WINDOW = 250        # 检查最新 250 个交易日
CALENDAR_MAX_DIFF_DAYS = 3   # 与联合交易日历差异 > 3 天 → WARN

# 数据根目录：futures/、equity/、stock/ 直接位于项目根目录下
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = PROJECT_ROOT


# ---------------------------------------------------------------------------
# 2. 违规结构
# ---------------------------------------------------------------------------
@dataclass
class Violation:
    """一条可定位的违规记录。"""
    file: str    # 相对数据根目录的文件路径（目录缺失时为目录名）
    rule: str    # 规则名，如 schema.contract / date.ascending / price.close_nan
    detail: str  # 人读描述：行号 + 日期 + 数值，保证可定位
    dates: tuple = ()  # 违规行 ISO 日期（YYYY-MM-DD）；用于对例外台账做行级匹配


# ---------------------------------------------------------------------------
# 3. 渲染助手（保证违规信息可定位：行号 + 日期 + 数值）
# ---------------------------------------------------------------------------
def fmt_date(x) -> str:
    """日期值渲染成 YYYY-MM-DD；NaT/None → 'NaT'；异常值原样 str。"""
    try:
        if pd.isna(x):
            return "NaT"
    except (TypeError, ValueError):
        pass
    try:
        return pd.Timestamp(x).strftime("%Y-%m-%d")
    except Exception:
        return str(x)


def fmt_num(x) -> str:
    """数值渲染；NaN → 'NaN'；浮点保留 6 位有效数字。"""
    try:
        if pd.isna(x):
            return "NaN"
    except (TypeError, ValueError):
        pass
    if isinstance(x, float):
        return f"{x:.6g}"
    return str(x)


def _render_rows(df: pd.DataFrame, positions: np.ndarray, k: int = 5) -> str:
    """把违规行渲染为 '行#i date=... open=... ...' 的样例串。

    行号为 0 基行号（pd.read_parquet 默认 RangeIndex 的行位置），
    与文件内行顺序一致，便于打开文件直接定位。
    """
    parts = []
    for p in positions[:k]:
        segs = [f"行#{p}"]
        for c in df.columns:
            val = df[c].iloc[p]
            if c == "date":
                segs.append(f"date={fmt_date(val)}")
            else:
                segs.append(f"{c}={fmt_num(val)}")
        parts.append(" ".join(segs))
    s = "; ".join(parts)
    if positions.size > k:
        s += f"（共 {positions.size} 行违规，仅列前 {k} 行）"
    return s


# ---------------------------------------------------------------------------
# 4. IO 助手（全部只读）
# ---------------------------------------------------------------------------
def list_parquet_files(data_root: Path, subdir: str) -> list[Path]:
    """列出契约目录下全部 parquet 文件（排序保证输出稳定）。"""
    d = Path(data_root) / subdir
    if not d.is_dir():
        return []
    return sorted(d.glob("*.parquet"))


def read_schema_names(path: str | Path) -> list[str]:
    """只读 parquet 元数据中的列名（不加载全表，开销极小）。"""
    import pyarrow.parquet as pq

    return list(pq.read_schema(str(path)).names)


def read_date_column(path: str | Path) -> pd.Series:
    """只读 date 列（列裁剪，避免加载整表）。"""
    return pd.read_parquet(str(path), columns=["date"])["date"]


def read_price_frame(path: str | Path) -> pd.DataFrame:
    """读取价格检查所需列（date + OHLCV）。"""
    return pd.read_parquet(str(path), columns=PRICE_CHECK_COLUMNS)


# ---------------------------------------------------------------------------
# 5. 规则 1：schema 契约
# ---------------------------------------------------------------------------
def check_schema(rel_path: str, actual_cols: list[str],
                 expected_cols: list[str]) -> list[Violation]:
    """契约规则 1：列名 + 顺序必须与契约**一字不差**（exact 等值比较）。

    为什么测：下游按列名/位置取数，列序漂移会静默串列；期货缺 settle
    则结算价类核算无法进行；股票缺任一契约列说明重写管线漏字段。
    exact 等值比较天然覆盖：缺 settle / 缺列 / 多列 / 乱序，全部 FAIL。
    """
    if list(actual_cols) == list(expected_cols):
        return []
    missing = [c for c in expected_cols if c not in actual_cols]
    extra = [c for c in actual_cols if c not in expected_cols]
    detail = (f"列名/顺序与契约不一致：期望 {list(expected_cols)}，"
              f"实际 {list(actual_cols)}")
    if missing:
        detail += f"；缺列: {missing}"
    if extra:
        detail += f"；多列: {extra}"
    if not missing and not extra:
        detail += "（列集合一致但顺序不同）"
    v = [Violation(rel_path, "schema.contract", detail)]
    # 期货缺 settle 单独点名，便于审核快速定位硬性契约违规
    if "settle" in expected_cols and "settle" in missing:
        v.append(Violation(rel_path, "schema.missing_settle",
                           "期货契约缺 settle 列（结算价），属硬性契约违规"))
    return v


# ---------------------------------------------------------------------------
# 6. 规则 2：date 质量
# ---------------------------------------------------------------------------
def check_date_quality(rel_path: str, dates: pd.Series) -> list[Violation]:
    """契约规则 2：date 列必须 dtype=datetime64、升序、无重复、无 NA。

    为什么测：date 是面板对齐与回测切片的主键——dtype 不对则
    merge/resample 行为不可预期；必须升序（切片与 diff 类因子依赖）；
    无重复（面板唯一性）；无 NA（键污染）。
    """
    v: list[Violation] = []

    # 2.1 dtype 必须是（naive）datetime64；object / date / tz-aware 都不行
    if not pd.api.types.is_datetime64_dtype(dates):
        v.append(Violation(rel_path, "date.dtype",
                           f"date 列 dtype={dates.dtype}，契约要求 datetime64（datetime64[ns]）"))
        # dtype 不对也继续用 to_datetime 分析顺序/重复，尽量多给定位信息；
        # 转换失败的值变 NaT，会并入下面的 NA 违规一起报告。
        s = pd.to_datetime(dates, errors="coerce")
    else:
        s = dates

    # 2.2 无 NA / NaT
    na_mask = s.isna().to_numpy()
    if na_mask.any():
        pos = np.flatnonzero(na_mask)
        v.append(Violation(rel_path, "date.na",
                           f"date 含 NA/NaT 共 {pos.size} 行: "
                           + _render_rows(s.to_frame("date"), pos, k=8)))

    # 2.3 升序（允许相邻相等——相等由 2.4 的重复规则抓）
    sn = s.dropna()
    if len(sn) > 1:
        arr = sn.to_numpy()
        desc = np.flatnonzero(arr[1:] < arr[:-1])
        if desc.size:
            i = int(desc[0])
            v.append(Violation(
                rel_path, "date.ascending",
                f"date 非升序：共 {desc.size} 处下降；首处 行#{sn.index[i + 1]} "
                f"date={fmt_date(sn.iloc[i + 1])} 早于前行(行#{sn.index[i]}) "
                f"date={fmt_date(sn.iloc[i])}"))
        # 2.4 无重复
        dup_mask = sn.duplicated(keep=False).to_numpy()
        if dup_mask.any():
            vc = sn[dup_mask].value_counts()
            top = ", ".join(f"{fmt_date(d)}x{c}" for d, c in vc.head(5).items())
            v.append(Violation(
                rel_path, "date.duplicate",
                f"date 存在重复：共 {int(dup_mask.sum())} 行分布在 {vc.size} 个日期；示例: {top}"))
    return v


# ---------------------------------------------------------------------------
# 7. 规则 3：价格合理性
# ---------------------------------------------------------------------------
def check_price_sanity(rel_path: str, df: pd.DataFrame) -> list[Violation]:
    """契约规则 3：价格合理性，违反任何一条即 FAIL。

    - close > 0，且 close 不得为 NaN（契约明确 NaN 也 FAIL）；
    - high >= low；
    - high >= max(open, close)；
    - low <= min(open, close)；
    - volume >= 0，且 volume 不得为 NaN（NaN 使比较不成立）；
    - open/high/low 含 NaN 时 OHLC 关系无法验证，同样 FAIL
      （与"NaN 参与比较视为违反该条"等价，拆成独立规则只是让信息可定位）。

    每条规则聚合成一条 Violation，detail 含 行号(0 基)+日期+数值（最多 5 例）。
    """
    v: list[Violation] = []
    miss = [c for c in PRICE_CHECK_COLUMNS if c not in df.columns]
    if miss:
        return [Violation(rel_path, "price.columns", f"缺少价格检查所需列: {miss}")]
    if len(df) == 0:
        return v

    # 列必须为数值 dtype；非数值列单独报 dtype 违规并跳过相关比较
    arrs: dict[str, "np.ndarray | None"] = {}
    for name in ("open", "high", "low", "close", "volume"):
        col = df[name]
        if not pd.api.types.is_numeric_dtype(col):
            v.append(Violation(rel_path, f"price.{name}.dtype",
                               f"{name} 列 dtype={col.dtype} 非数值，无法进行价格检查"))
            arrs[name] = None
        else:
            arrs[name] = col.to_numpy(dtype="float64", na_value=np.nan)

    o, h, l, c, vol = (arrs["open"], arrs["high"],
                       arrs["low"], arrs["close"], arrs["volume"])
    sub = df[PRICE_CHECK_COLUMNS]

    def add(rule: str, mask: "np.ndarray", describe: str) -> None:
        pos = np.flatnonzero(mask)
        if pos.size:
            iso = tuple(pd.Timestamp(df["date"].iloc[p]).strftime("%Y-%m-%d")
                        if pd.notna(df["date"].iloc[p]) else "NaT"
                        for p in pos)
            v.append(Violation(rel_path, rule,
                               f"{describe} 共 {pos.size} 行: " + _render_rows(sub, pos),
                               dates=iso))

    if c is not None:
        add("price.close_nan", np.isnan(c), "close 为 NaN（契约明确 FAIL）")
        add("price.close_nonpositive", (~np.isnan(c)) & (c <= 0), "close<=0")
    if o is not None and h is not None and l is not None:
        add("price.ohlc_nan", np.isnan(o) | np.isnan(h) | np.isnan(l),
            "open/high/low 存在 NaN（OHLC 关系无法验证）")
    if h is not None and l is not None:
        nn = (~np.isnan(h)) & (~np.isnan(l))
        add("price.high_ge_low", nn & (h < l), "high<low")
    if h is not None and o is not None and c is not None:
        nn = (~np.isnan(h)) & (~np.isnan(o)) & (~np.isnan(c))
        add("price.high_ge_max_oc", nn & (h < np.maximum(o, c)), "high<max(open,close)")
    if l is not None and o is not None and c is not None:
        nn = (~np.isnan(l)) & (~np.isnan(o)) & (~np.isnan(c))
        add("price.low_le_min_oc", nn & (l > np.minimum(o, c)), "low>min(open,close)")
    if vol is not None:
        add("price.volume_nan", np.isnan(vol), "volume 为 NaN")
        add("price.volume_negative", (~np.isnan(vol)) & (vol < 0), "volume<0")
    return v


# ---------------------------------------------------------------------------
# 8. 规则 4（WARN 级）：跨品种日历对齐
# ---------------------------------------------------------------------------
def find_symbol_file(files: list[Path], symbol: str) -> Path | None:
    """在文件列表中定位品种对应的文件。

    命名约定（docs/schema_contract.md）：文件名即标的 ID，期货主力连续
    目录形如 AG_main.parquet；兼容 AG.parquet / AG_xxx.parquet 变体。
    用 '_'-边界匹配避免 M 误命中 MA、TA 误命中 TAO 之类。
    """
    s = symbol.upper()
    # [(path, stem)] 按文件名排序，保证匹配结果确定
    pairs = sorted(((f, f.stem.upper()) for f in files), key=lambda t: t[0].name)
    for f, stem in pairs:
        if stem == f"{s}_MAIN":
            return f
    for f, stem in pairs:
        if stem == s:
            return f
    pref = [f for f, stem in pairs if stem.startswith(f"{s}_")]
    return pref[0] if pref else None


def collect_liquid_symbol_dates(data_root: Path) -> dict[str, pd.DatetimeIndex]:
    """抽取 futures/continuous 中实际存在的流动性品种的最新
    CALENDAR_WINDOW 个交易日（每个品种取自身最近 250 个日期）。"""
    files = list_parquet_files(data_root, "futures/continuous")
    out: dict[str, pd.DatetimeIndex] = {}
    for sym in LIQUID_FUTURES_SYMBOLS:
        f = find_symbol_file(files, sym)
        if f is None:
            continue
        s = read_date_column(f).dropna()
        if len(s) == 0:
            continue
        out[sym] = pd.DatetimeIndex(s.tail(CALENDAR_WINDOW))
    return out


def check_calendar_alignment(latest_dates: dict[str, pd.DatetimeIndex]) -> list[str]:
    """契约规则 4（WARN 级，不判 FAIL）：跨品种日历对齐。

    为什么测：跨品种对齐是组合回测的前提；某品种在最新 250 个交易日里
    比联合交易日历少 >3 天，说明数据滞后或日历错位。这是质量信号而非
    硬性错误 → 仅 WARN 并打印差异样本。
    """
    if len(latest_dates) < 2:
        return []
    union: set = set()
    for idx in latest_dates.values():
        union |= set(idx)
    msgs = []
    for sym in sorted(latest_dates):
        missing = sorted(union - set(latest_dates[sym]))
        if len(missing) > CALENDAR_MAX_DIFF_DAYS:
            sample = ", ".join(fmt_date(d) for d in missing[:5])
            msgs.append(
                f"[WARN] 日历对齐 {sym}: 比联合交易日历少 {len(missing)} 天 "
                f"(>{CALENDAR_MAX_DIFF_DAYS} 天)，差异样本: {sample}")
    return msgs


# ---------------------------------------------------------------------------
# 8.5 价格例外台账（契约 v1.2）：reports/price_exceptions_*.csv 全量合并加载
# ---------------------------------------------------------------------------
EXCEPTIONS_GLOB = "reports/price_exceptions_*.csv"


def _norm_rule(rule: str) -> str:
    """规则名归一：取末段（'price.low_le_min_oc' 与 'low_le_min_oc' 同一规则）。

    台账可能由治理代理用短名登记，校验器用带前缀全名——双侧归一后匹配。
    """
    return (rule or "").strip().split(".")[-1]


def load_price_exceptions(data_root) -> dict:
    """加载全部价格例外台账，合并为 {(file_posix, rule_norm): set(date_iso)}。

    台账由治理流程产出（经独立源复核后仍存在的违规才允许登记），
    质量门对命中条目降级为 EXCEPTED：明细仍打印，但不计入 FAIL。
    规则名双侧归一（取末段），容 'price.' 前缀差异。
    文件缺失 → 返回空 dict（无例外，行为与旧版一致）。
    """
    import csv as _csv
    out: dict = {}
    for path in sorted(Path(data_root).glob(EXCEPTIONS_GLOB)):
        try:
            with open(path, encoding="utf-8-sig", newline="") as fh:
                for row in _csv.DictReader(fh):
                    f = (row.get("file") or "").strip().replace("\\", "/")
                    rule = _norm_rule(row.get("rule") or "")
                    d = (row.get("date") or "").strip()
                    if f and rule and d:
                        out.setdefault((f, rule), set()).add(d)
        except Exception as e:  # 台账损坏不阻塞校验，但必须高声提示
            print(f"[WARN] 例外台账读取失败 {path}: {e}")
    return out


def split_excepted(violations: list, exceptions: dict) -> tuple:
    """按 (file, rule, dates) 行级匹配把违规分为 (真实, 已豁免)。

    只有违规行的**全部**日期都在台账中才判 EXCEPTED；部分命中仍算真实
    违规（诚实优先：剩余未复核的日期必须人工处理）。
    """
    real, excepted = [], []
    for v in violations:
        hit = exceptions.get((v.file.replace("\\", "/"), _norm_rule(v.rule)))
        if hit and v.dates and set(v.dates) <= hit:
            excepted.append(v)
        else:
            real.append(v)
    return real, excepted


# ---------------------------------------------------------------------------
# 9. pytest fixtures
# ---------------------------------------------------------------------------
def selected_dirs_from_env() -> list[str]:
    """支持用环境变量 DQ_SUBDIRS 抽样运行部分目录（逗号分隔），缺省=全部契约目录。

    例: DQ_SUBDIRS=futures/continuous,futures/weekly pytest tests/test_data_quality.py
    （并行重写数据期间用于抽样 smoke test。）
    """
    raw = os.environ.get("DQ_SUBDIRS", "").strip()
    if not raw:
        return sorted(CONTRACT)
    dirs = [d.strip().replace("\\", "/") for d in raw.split(",") if d.strip()]
    unknown = [d for d in dirs if d not in CONTRACT]
    if unknown:
        raise pytest.UsageError(
            f"DQ_SUBDIRS 含未登记目录 {unknown}；契约目录仅有 {sorted(CONTRACT)}")
    return dirs


@pytest.fixture(scope="session")
def data_root() -> Path:
    """数据根目录（可用环境变量 DQ_DATA_ROOT 覆盖，便于对快照校验）。"""
    return Path(os.environ.get("DQ_DATA_ROOT", str(DATA_ROOT)))


@pytest.fixture(scope="session")
def selected_dirs() -> list[str]:
    """本次 pytest 运行覆盖的契约目录（受 DQ_SUBDIRS 控制）。"""
    return selected_dirs_from_env()


@pytest.fixture(scope="session")
def price_exceptions(data_root) -> dict:
    """价格例外台账 {(file, rule): {date,...}}（契约 v1.2；无台账时为空）。"""
    return load_price_exceptions(data_root)
