# Schema 契约（v1.0 · 2026-12-01）

本文件是所有数据目录的**唯一 schema 权威**。任何写入/重写数据的脚本必须遵守；不合规文件会在 `pipeline/run_checks.py` 中被判 FAIL。

## 通用规则

1. 列名一律**英文 snake_case**；禁止中文列名入库。
2. `date` 列类型：`datetime64[ns]`，升序、无重复、无缺失。
3. 每个文件 = 一个标的/品种，文件名即 ID（如 `AG_main.parquet`、`000001_daily.parquet`）；文件内**不得**再冗余存放 symbol/code 列（历史遗留的 `symbol`、`股票代码` 列在重写时删除，迁移日志中留痕）。
4. 重命名映射发生时，必须写入 `reports/migration_<date>.csv`（列：file, old_col, new_col, action, note）。
5. 同语义多列并存时（如 `持仓量` 与 `open_interest`）：以英文列为准；若数值冲突（非 NA 处不一致），按 5a 处置并写入迁移日志。
   - **5a（v1.1 修订）**：冲突行中若一方为 0/NA、另一方 >0，取**正值方**（同一数据快照内的同指标兜底，不属伪造数据）；双方均 >0 且不等时，保留英文列并记录冲突样本数。
   - 修订依据：RB_main 等品种 2026-03-16~04-09 上游切换期英文列丢真值、hold 兜底（备份可证），一律取英文列会摧毁该窗口真实持仓量。

## 期货（futures/continuous, futures/weekly, futures/continuous_shfe_adj）

> **v1.2（2026-12-01）新增**：周线派生字段聚合规则——weekly 的 settle 可由同品种日线的周末日 settle 聚合（action=aggregate_from_daily，台账留痕）；源日线该值亦缺失时保持 NA。此为**有据聚合**，不属伪造。另增价格例外台账机制：经独立源复核后仍存在的价格违规，登记 `reports/price_exceptions_<date>.csv`（file,date,rule,source_value,evidence），质量门对已登记条目降级为 EXCEPTED（明细仍打印，退出码不计 FAIL）。

标准列（顺序固定）：

```
date, open, high, low, close, volume, open_interest, settle
```

映射规则：
| 原列 | 目标列 | 说明 |
|------|--------|------|
| `持仓量` | `open_interest` | 中文持仓量 |
| `hold` | `open_interest` | hold=持仓量 |
| `动态结算价` | `settle` | 动态结算价≈结算价 |
| `settle` | `settle` | 保留 |
| `symbol` | （删除） | 冗余，文件名即 ID |

- 若同时存在 `持仓量` 与 `open_interest`（或 `hold`），须先比对一致性再按规则 5 合并。
- 若原文件无 `settle`：生成 `settle` 列并置 NA（不伪造数据），迁移日志注明 `settle=NA_added`。
- 校验：重写前后**行数严格一致**；date 范围一致；除重命名列外其余列数值逐行一致。

## 股票（equity/daily, equity/weekly, stock/*.parquet）

标准列（顺序固定）：

```
date, open, high, low, close, volume, amount, turnover, pct_change, change, amplitude, adj_factor
```

映射规则：
| 原列 | 目标列 | 说明 |
|------|--------|------|
| `股票代码` | （删除） | 文件名即代码 |
| `成交额` | `amount` | |
| `换手率` | `turnover` | |
| `涨跌幅` | `pct_change` | 单位 % |
| `涨跌额` | `change` | |
| `振幅` | `amplitude` | |
| `open_interest` | （删除） | 股票无持仓量；仅当**全库验证**该列恒为 0/NA 时才删除，否则保留并记日志 |

- 若部分列缺失（如无 `turnover`）：补 NA 列占位，保持列顺序完整。
- 校验同期货：行数一致、date 范围一致、数值逐行一致。

## 目录语义（详见 README catalog）

| 目录 | 内容 | 频率 |
|------|------|------|
| `futures/continuous/` | 主力连续合约 OHLCV+OI+settle | 日 |
| `futures/weekly/` | 主力连续周线 | 周 |
| `equity/daily/` | A 股日线（含复权因子） | 日 |
| `equity/weekly/` | A 股周线 | 周 |
| `stock/` | 验证用抽样股票（与 equity/daily 部分重叠） | 日 |
| `fund/daily/` `hk/daily/` `macro/index/` | 基金/港股/宏观指数 | 日 |
| `calendar/` `mapping*/` | 交易日历、品种映射 | 静态 |
