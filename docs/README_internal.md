# CTA 量化数据仓库

本地 Parquet 数据仓库，服务 CTA（期货趋势）与 A 股多资产量化研究。**一切 schema 以 [docs/schema_contract.md](docs/schema_contract.md)（v1.1）为唯一权威**；目录现状登记见 [docs/data_catalog.md](docs/data_catalog.md)。

> 数据仅在本机维护（parquet/db/csv 不入 git）；工程化基线快照备份于 `D:/My project/cta_research/_backup_extend_20261201/pre_engineering_archive_20261201`（仓内隔离区，只读）。

## 目录总览（详情与逐目录结论见 [docs/data_catalog.md](docs/data_catalog.md)）

```mermaid
graph TD
    ROOT[cta_research] --> FUT[futures/]
    ROOT --> EQ[equity/]
    ROOT --> ST[stock/ 契约内·抽样]
    ROOT --> AUX[fund/ hk/ macro/]
    ROOT --> CAL[calendar/ + mappings/]
    ROOT --> ENG[docs/ pipeline/ tests/ scripts/ reports/ logs/]
    FUT --> C1[continuous 🟢 主力日线·核心]
    FUT --> W1[weekly 🟢 主力周线]
    FUT --> ADJ[continuous_shfe_adj 🟠 仅设计文档]
    FUT --> B1[basis / main_contract / warehouse 🟠 未契约化]
    FUT --> E1[daily/intraday/position_rank/fees/limit/basic ⚪ 空]
    EQ --> D1[daily 🟢 A股日线·核心]
    EQ --> WK[weekly 🟡 全部停更+历史负价]
    EQ --> BC[basic / constituents 🟠] 
    EQ --> IND[industry / leader ⚪ 空]
    AUX --> A1[未契约化遗留 schema]
    CAL --> C2[交易日历 + 期货↔股票/ETF 映射库]
```

| 分区 | 状态 | 内容 |
|---|---|---|
| `futures/continuous` `futures/weekly` | 🟢 契约 8 列 | 主力连续日/周线，84+36 文件，最新 2026-11-30 / 2026-12-04 |
| `equity/daily` `equity/weekly` `stock` | 🟢/🟡 契约 12 列 | A 股日/周线 + 抽样验证集，897+148+304 文件 |
| `futures/basis` `main_contract` `warehouse`、`equity/basic` `constituents`、`fund/daily` `hk/daily` `macro/index` | 🟠 未契约化 | 辅助数据，用前看 catalog 已知缺口 |
| `calendar/` `mappings/` `futures_research.db` | 🟢 | 交易日历、期货↔股票/ETF 映射（sqlite）、品种参数研究库 |
| 12 个空目录（`futures/daily` 等） | ⚪ | 见 catalog §4 空目录清单，处置待定 |

## 快速上手（契约列名）

```python
import pandas as pd

# 期货主力连续（契约 8 列：date,open,high,low,close,volume,open_interest,settle）
rb = pd.read_parquet("futures/continuous/RB_main.parquet").set_index("date")
print(rb[["close", "open_interest"]].tail())   # 注意：部分文件 settle=NA（见 catalog §6 问题1）

# A 股日线（契约 12 列：date,open,high,low,close,volume,amount,turnover,pct_change,change,amplitude,adj_factor）
py = pd.read_parquet("equity/daily/000001_daily.parquet").set_index("date")
ret = py["pct_change"] / 100                    # 涨跌幅单位 %
```

- 文件名即 ID：`futures/continuous/RB_main.parquet`、`equity/daily/000001_daily.parquet`、`stock/sh600000.parquet`。
- 文件内**无** symbol/code 冗余列（契约规则 3）。
- `equity/weekly` 当前历史负价严重、整目录停更（catalog §6 问题3/6）；`stock/` 11 文件价格列为 string（修复中）——**回测取数优先 `futures/continuous` 与 `equity/daily` 最新批次文件**。

## 质量门（每次数据变更后必跑）

```bash
python pipeline/run_checks.py                              # 全部 5 个契约目录，只读，报告落 reports/
python pipeline/run_checks.py --dir futures/continuous     # 抽查单目录（--dir 可重复）
pytest tests/test_data_quality.py                          # 同规则的 pytest 门禁
DQ_SUBDIRS=futures/continuous,futures/weekly pytest tests/test_data_quality.py  # 抽样
```

- 退出码：0=无 FAIL（允许 WARN 日历对齐），1=存在 FAIL 必须修复，2=用法错误。
- 当前基线（2026-12-01 21:11 报告）：1,469 文件中 1,358 PASS / 111 FAIL（价格一致性历史存量 + stock dtype 修复中），明细见 `reports/validation_20261201_211142.txt` 与 catalog §6 治理台账。
- 规则清单与用法详见 [pipeline/README.md](pipeline/README.md)；规则实现与测试共用 `tests/conftest.py`。

## 更新流程现状（手动 + 校验门）

1. **现状**：无自动调度。更新 = 用 `scripts/`（legacy 取数脚本：`ak.futures_main_sina` / `ak.stock_zh_a_hist` 等）手动增量抓取 → 落 parquet。
2. **硬约束**：任何写入必须符合契约列名/顺序/dtype，重命名与删除列必须登记 `reports/migration_<date>.csv` 台账；**禁止伪造数据**（缺失补 NA，冲突按契约 v1.1 规则 5a 取正值方）。
3. **落地动作**：跑 `python pipeline/run_checks.py` 直到退出码 0；报告与迁移台账入库留痕；如涉及结构变更先修订契约文档。
4. **停更缺口**（待补数）：equity/weekly 全部 148 文件止于 2026-03；equity/daily 98 文件止于 2026-03/04；stock 整目录止于 2026-03-13。

## 备份与迁移台账

| 资产 | 位置 | 说明 |
|---|---|---|
| 工程化前全量快照 | `D:/My project/cta_research/_backup_extend_20261201/pre_engineering_archive_20261201`（仓内隔离区，只读） | 一切回滚与逐字节比对的基线 |
| 过程备份/隔离区（仓内，不入 git） | `_backup_extend_20261201/`、`futures/_backup_20261201/`、`futures/_backup_weekly_20261201/`、`futures/_fix_cn_columns_20261201/`、`futures/_QUARANTINE_fake_2h_20261201/` | QUARANTINE 内 36 个 `*_2h.parquet` 为**已证伪造数据**，严禁使用 |
| 期货迁移台账 | `reports/migration_futures_20261201.csv`（253 条，追加式） | 一轮 schema 统一 + 二轮 5a 修复（64 文件 1,731 行） |
| 股票迁移台账 | `reports/migration_equity_20261201.csv`（19,815 条） | 1,349 文件契约 12 列统一；open_interest 全零删除有据 |
| 修复报告 | `reports/schema_fix_futures_report.md`、`reports/schema_fix_equity_report.md` | 逐文件验证证据 |
| 质量报告 | `reports/validation_*.txt`（run_checks 自动落盘） | 最新：2026-12-01 21:11 |

## 根目录职责速查

- `docs/` 契约 + catalog　·　`pipeline/` 质量门入口　·　`tests/` 数据质量测试（与门禁共用规则）
- `scripts/` 一次性与 legacy 脚本　·　`reports/` 校验报告与迁移台账　·　`logs/` 旧版检查日志
- `futures_research.db` walk_forward 研究产物（品种分位阈值/仓位因子参数，2 表，非行情）
