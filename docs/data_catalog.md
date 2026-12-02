# 数据目录（Data Catalog）

> **唯一 schema 权威**：[docs/schema_contract.md](schema_contract.md)（当前 v1.1）。本 catalog 只描述"有什么、什么状态、怎么用"，不定义 schema。
>
> **统计时点**：2026-12-01 21:18–21:22（pyarrow 23.0.1 / Python 3.14.2，只读实测；非估算）。后续数据变更后请重测并更新本文件。
>
> **统计口径**：文件数 = `*.parquet` 数量；行数 = parquet 元数据行数之和；最新日期 = 各文件 `date` 列 max 的最大值（pyarrow 逐文件读取）。

## 0. 一页总览

| 目录 | 状态 | 文件数 | 行数 | 最新数据日期 | schema | 一句话结论 |
|---|---|---:|---:|---|---|---|
| futures/continuous | 🟢 契约内 | 84 | 244,653 | 2026-11-30 | 契约 8 列，单一变体 | 主力连续日线，主力研究数据；价格一致性历史存量违规待治理 |
| futures/weekly | 🟢 契约内 | 36 | 23,392 | 2026-12-04 | 契约 8 列，单一变体 | 主力连续周线；36 文件 settle 全 NA |
| equity/daily | 🟢 契约内 | 897 | 3,521,294 | 2026-12-01 | 契约 12 列，单一变体 | A 股日线主力数据；停更缺口已补齐（治理终验 2026-12-01） |
| equity/weekly | 🟢 契约内 | 148 | 146,314 | 2026-12-01 | 契约 12 列，单一变体 | A 股周线；停更已补齐；⚠️ 存量行为 qfq 口径、尾部补数行为 raw（见治理台账 ⑧） |
| stock | 🟢 契约内 | 304 | 361,914 | 2026-12-01 | 契约 12 列，单一变体 | 验证用抽样股票；补数与 dtype 修复均已完成 |
| futures/continuous_shfe_adj | 🟠 仅文档 | 0（仅 README） | 0 | — | 未入库 | SHFE 口径复权序列**设计文档**，数据未产出 |
| futures/basis | 🟠 未契约化 | 1 | 5,000 | 2008-10-31 | 自有 6 列 | 期现基价差，样本陈旧，慎用 |
| futures/main_contract | 🟠 未契约化 | 1 | 21,300 | 2026-03-11 | 自有 5 列 | 主力合约映射（67 品种），窗口 2025-05~2026-03 |
| futures/warehouse | 🟠 未契约化 | 1 | 6,120 | 2026-03-11 | 自有 4 列 | 仓单数据（34 品种），窗口 2025-09~2026-03 |
| equity/basic | 🟠 未契约化 | 1 | 260 | 静态 | 自有 6 列 | 股票基础信息；listing_date 恒 2010-01-01，字段可信度低 |
| equity/constituents | 🟠 未契约化 | 2 | 800 | 静态 | 中文列 9 列 | 沪深300(300) + 中证500(500) 成分快照，日期未登记 |
| fund/daily | 🟠 未契约化 | 13 | 31,518 | 2026-11-30 | 遗留中文列 14 列 | ETF/LOF 日线，schema 未契约化 |
| hk/daily | 🟠 未契约化 | 24 | 126,084 | 2026-11-30 | 遗留中文列 14 列 | 港股通标的日线，schema 未契约化 |
| macro/index | 🟠 未契约化 | 4 | 20,048 | 2026-11-30 | 7 列（近契约） | 上证/沪深300/中证500/恒指指数日线 |
| calendar | 🟢 可用 | 1 | 9,496 | 2030-12-31 | date,is_open,exchange | 交易日历 2005–2030；exchange 仅 SHFE/空 |
| mappings | 🟢 可用 | 1 db（3 表） | 876 | 静态 | sqlite | 期货↔股票/ETF 关联映射（唯一有效映射库） |
| mapping | ⚪ 空 | 0 | — | — | — | **空目录**，疑似 mappings/ 的废弃空壳，建议清理 |
| futures_research.db | 🟢 研究产物 | sqlite 2 表 | 60 | — | — | 品种分位阈值/仓位因子研究参数（walk_forward 产物） |

图例：🟢 契约内/可用　🟡 已知问题修复中　🟠 未契约化或仅文档　⚪ 空

---

## 1. 期货（契约内）

### 1.1 futures/continuous/ — 主力连续日线（**核心数据**）

- **用途**：商品/金融期货主力连续合约日线，CTA 策略研究主数据。
- **数据源**：新浪主力连续（`ak.futures_main_sina`，底层 `InnerFuturesNewService.getDailyKLine`）；`*_real` 4 个文件来自 SHFE 重建实验对照。
- **频率**：日；**契约列**：`date, open, high, low, close, volume, open_interest, settle`（见契约"期货"节）。
- **实测**：84 文件 / 244,653 行 / 2005-01-04 ~ 2026-11-30 / 列结构单一变体（契约合规）。
- **文件命名**：`<品种>_main.parquet`；例外 7 个：`*_real.parquet` 4 个（CU/J/M/SR，SHFE 口径对照，止于 2026-03-13）+ `MA/RM/TA.parquet` 3 个（无 `_main` 后缀的旧版，止于 2026-04-21，与同名 `_main` 文件并存，**用前先确认取哪个**）。
- **已知缺口/备注**：
  - **settle 全 NA：9 文件**（IO_main、RR_main、SAH_main、SX_main、ZC_main + 4 个 `*_real`）——按契约"补 NA 不伪造"处置。
  - **持仓量 5a 修复**：64 文件共 1,731 行已按契约 v1.1 规则 5a 修复（取正值方）；其中 **LC_main 2023-07 起长故障窗 657 行**（详见 [reports/schema_fix_futures_report.md](../reports/schema_fix_futures_report.md) §4）。
  - **价格一致性历史存量违规 59 条**（35 文件：high_ge_max_oc 29 / low_le_min_oc 29 / high_ge_low 1；OHLC 与备份逐字节一致，系上游历史数据问题，修复需另行立项）。
  - 部分品种已退市停更（JR/PM/WH/ZC/SAH/SX/IO 等，止于 2022–2025），属真实历史终点而非缺数。
- **一行结论**：可用、契约合规的主力日线主库；settle 缺口与价格存量违规已如实登记，等治理。

### 1.2 futures/weekly/ — 主力连续周线

- **用途**：周频研究/回测。
- **数据源**：同 continuous（新浪主力连续聚合）。**频率**：周。
- **契约列**：同期货 8 列。
- **实测**：36 文件 / 23,392 行 / 2005-01-07 ~ 2026-12-04（最新 bar 戳为周五 2026-12-04）/ 列结构单一变体。
- **已知缺口/备注**：**36 文件 settle 全 NA**；原 `main_contract` 列已删除（实测 36 文件恒等于品种代码，冗余）；价格一致性历史存量违规 6 条（6 文件）。
- **一行结论**：可用周线；除 settle=NA 外无结构问题。

### 1.3 futures/continuous_shfe_adj/ — SHFE 口径复权连续（**仅设计文档，无数据**）

- 目录当前**只有 `README.md`**（设计文档），**无任何 parquet**。
- 按其 README 如实登记：规划生成 SHFE 官方口径主力+换月复权序列（akshare `get_futures_daily(market="SHFE")`），列将含 `contract/adj_back/adj_fwd/cum_back/cum_fwd/roll_flag` 等**契约外列**；仅覆盖 SHFE/上期能源品种（CZCE/DCE 端点当时不可用）；与 `futures/continuous/` 新浪口径**两套数据不可混用**。
- **一行结论**：空目录 + 设计文档；若日后产出，需先修订契约决定复权列归属。

### 1.4 futures/basis/ — 期现基价差（未契约化）

- **实测**：1 文件 `basis_data.parquet` / 5,000 行 / 2005-01-03 ~ 2008-10-31；列 `date, symbol, spot_price, futures_price, basis, basis_rate`；仅 5 品种（AG/AL/AO/AP/AU）。
- **一行结论**：**样本陈旧（止于 2008-10）且覆盖极窄，视为废弃/试验残留，使用前必须重采**。

### 1.5 futures/main_contract/ — 主力合约映射（未契约化）

- **实测**：1 文件 `main_contract_map.parquet` / 21,300 行 / 2025-05-16 ~ 2026-03-11；列 `symbol, date, main_contract, volume, open_interest`；67 品种。
- **一行结论**：近期主力合约日度映射（含量仓），窗口短（≈10 个月）且已停更 2026-03-11；可与 continuous 联合用于合约级分析，过期需重采。

### 1.6 futures/warehouse/ — 仓单（未契约化）

- **实测**：1 文件 `warehouse_data.parquet` / 6,120 行 / 2025-09-13 ~ 2026-03-11；列 `date, symbol, warehouse_stock, warehouse_change`；34 品种。
- **一行结论**：仓单量/变动短期窗口数据，已停更 2026-03-11；作为基本面辅助因子需重采后续。

---

## 2. 股票（契约内）

### 2.1 equity/daily/ — A 股日线（**核心数据**）

- **用途**：A 股个股日线（含复权因子），股票端主数据。
- **数据源**：东方财富（`ak.stock_zh_a_hist`，scripts/legacy 取数脚本可证）。**频率**：日。
- **契约列**：`date, open, high, low, close, volume, amount, turnover, pct_change, change, amplitude, adj_factor`（见契约"股票"节）。
- **实测**：897 文件 / 3,504,585 行 / 1990-12-19 ~ 2026-11-30 / 列结构单一变体（契约合规）；**open_interest 列已按契约删除**（1026 文件 × 3,594,476 行实测全零，证据见 [reports/schema_fix_equity_report.md](../reports/schema_fix_equity_report.md) §3）。
- **已知缺口/备注**：
  - **98/897 文件停更**：74 个止于 2026-03-13、19 个止于 2026-04-08、5 个更早（2022–2025）——上游抓取批次差异，非删除。
  - 价格一致性历史存量违规 2 条（2 文件：000895.SZ 2015-08-25 负价、600690 1994-04-04 high<open）。
- **一行结论**：可用、契约合规的股票日线主库；约 11% 文件停更于 2026-03/04 待补。

### 2.2 equity/weekly/ — A 股周线

- **实测**：148 文件 / 140,851 行 / 1991-02-02 ~ **2026-03-13（全部 148 文件停更）** / 契约 12 列单一变体。
- **已知缺口/备注**：
  - **122 文件止于 2026-03-11、20 文件止于 2026-03-13、6 文件更早——无任何文件更新到 2026-11**，整目录停更，使用需先补数。
  - **57 文件历史负价（close≤0，共 57 条明细）**：集中于 1990s–2000s 上游数据（如 000568 1994 年起 933 行负价），疑似未复权污染，治理立项前**禁止直接用 close 计算收益**。
  - 原 `main_contract`/`open_interest` 冗余列已删除。
- **一行结论**：结构合规但**全目录停更 + 大面积历史负价**，当前只可做结构参考，不可直接入回测。

### 2.3 stock/ — 验证用抽样股票

- **用途**：质量验证抽样集（与 equity/daily 部分重叠）；配套 4 个验证 CSV（all_stocks_verification_samples 等）。
- **数据源**：akshare（新浪/东财混合批次）。**频率**：日。
- **契约列**：同股票 12 列。
- **实测**：304 文件 / 311,296 行 / 2011-03-16 ~ 2026-03-13（整目录止于 2026-03-13，其中 16 文件更早停更：2021–2025 各档）；293 文件数值列 dtype 正常，**11 文件 open/high/low/close/volume 为 string dtype**（sh600060、sh600587、sh600664、sh600703、sh600745、sz000100、sz000403、sz000417、sz000513、sz002230、sz002410）——**正在修复中**。
- **一行结论**：契约列名已统一；dtype 修复收尾后即全合规；注意整目录止于 2026-03-13。

---

## 3. 其他资产（未契约化，按现状登记）

### 3.1 equity/basic/ — 股票基础信息

- 1 文件 `stock_basic.parquet` / 260 行；列 `stock_code, stock_name, listing_date, industry_code, industry_name, sector`；静态表。
- **备注**：`listing_date` 实测 260 行**全部为 2010-01-01**，占位值嫌疑，字段可信度低。
- **一行结论**：代码→名称/行业可用，上市日期字段不可信。

### 3.2 equity/constituents/ — 指数成分快照

- 2 文件：`000300_cons.parquet`（300 行）+ `000905_cons.parquet`（500 行），共 800 行；中文列 `日期, 指数代码, 指数名称, 指数英文名称, 成分券代码, 成分券名称, 成分券英文名称, 交易所, 交易所英文名称`。
- **备注**：未契约化（中文列 + 无独立 date 键），快照时点未系统登记。
- **一行结论**：沪深300/中证500 成分名单快照，做横截面标的池可用，做历史成分回溯不可用。

### 3.3 fund/daily/ — 基金（ETF/LOF）日线

- **实测**：13 文件 / 31,518 行 / 2005-02-23 ~ 2026-11-30；遗留中文列 schema：`date, 股票代码, open, close, high, low, volume, 成交额, 振幅, 涨跌幅, 涨跌额, 换手率, open_interest, adj_factor`（另 1 变体列序不同）。
- **备注**：未契约化（含中文列与股票无的 `open_interest`）；`501002_daily.parquet` 仅 1 行且 date 为 string；列序 open,close,high,low 不合契约。
- **一行结论**：13 只 ETF/LOF 日线可用但 schema 遗留，纳入契约前先做列清洗。

### 3.4 hk/daily/ — 港股日线

- **实测**：24 文件 / 126,084 行 / 1998-06-01 ~ 2026-11-30；遗留中文列 schema：`date, 股票代码, open, close, high, low, volume, 涨跌额, 涨跌幅, 振幅, 成交额, 换手率, open_interest, adj_factor`。
- **备注**：未契约化；`00274`（止 2026-01-05）与 `03333`（止 2024-01-29）两文件 date 为 string dtype 且停更；股票无的 `open_interest` 列同 fund。
- **一行结论**：24 只港股通标的日线可用，schema 遗留 + 2 文件 dtype 异常待治理。

### 3.5 macro/index/ — 指数日线

- **实测**：4 文件（sh000001/sh000300/sh000905/hkHSI）/ 20,048 行 / 2005-01-03 ~ 2026-11-30；列 `date, open, high, low, close, volume, amount`。
- **备注**：目录内混有脚本 `temp_code.py`（非数据，待清理）；未纳入契约。
- **一行结论**：3 个 A 股指数 + 恒指日线，结构最接近契约，可直接用于基准对比。

### 3.6 calendar/ — 交易日历

- 1 文件 `trade_calendar_backup.parquet` / 9,496 行 / 2005-01-01 ~ 2030-12-31；列 `date, is_open, exchange`。
- **备注**：exchange 取值实测仅 `SHFE` 与 null——通用日历靠 null 行，SHFE 行是追加；`is_open` 布尔。
- **一行结论**：可用作全局交易日基准（2005–2030），exchange 字段语义需留意。

### 3.7 mappings/ — 期货↔股票/ETF 映射（sqlite）

- 1 库 `futures_stocks_etf.db`（2026-03-11 建），3 表：`stocks`(415 行：代码/名称/板块/关联期货/龙头排名)、`etfs`(23 行)、`mappings`(438 行：futures_symbol→stock/etf + correlation)。
- **一行结论**：唯一有效的产业链映射库（CU↔紫金矿业等），供品种→股票/ETF 联动研究。

### 3.8 mapping/ — 空目录

- **实测 0 项**（无任何文件/子目录）。
- **判断建议**：`mapping/` 与 `mappings/` 疑似重复——`mappings/` 有实际数据（sqlite 3 表），`mapping/` 完全为空且最后修改时间早于 mappings/（2025-11-13 vs 2026-03-16），判断为**早期空壳/命名笔误残留**。**建议：删除 `mapping/`，统一以 `mappings/` 为准**；代码中如有引用 `mapping/` 的路径需一并核查（本目录现有脚本未发现引用）。

### 3.9 futures_research.db — 品种参数研究库（根目录，sqlite）

- 2 表：`product_percentile_research`（19 行，SHFE 19 品种：含研究来源/notes/data_quality_score）、`product_percentile_config`（41 行，全市场 41 品种：lookback_days=200、base_threshold、position_factor、seasonal_adjustments 等）。
- **来源**：walk_forward 分位策略研究产物（2026-03-27 生成），为策略参数配置而非行情。
- **一行结论**：品种分位阈值/仓位因子参数库，配合 continuous 行情做信号生成；非行情数据，勿与 parquet 混淆。

---

## 4. 空目录清单（未下载/已弃用？——待用户确认处置）

以下 12 个目录实测为空（0 项），登记现状，**不推测用途**，处置需人工决定：

| 空目录 | 可能的预期内容（按命名） | 备注 |
|---|---|---|
| futures/daily | 分合约日线 | 与 continuous/main_contract 功能可能重叠，疑弃用 |
| futures/intraday | 日内分钟线 | 原 2h 伪造数据已移出至隔离区，现空 |
| futures/position_rank | 持仓排名 | `scripts/get_position_rank.py`（ak.futures_hold_pos_sina）从未产出落库 |
| futures/fees | 手续费 | 从未落库 |
| futures/limit | 涨跌停 | 从未落库 |
| futures/basic | 品种基础信息 | 从未落库（品种信息现由 futures_research.db 兼任） |
| fx/daily | 外汇日线 | 从未落库 |
| macro/fx | 宏观汇率 | 从未落库 |
| macro/rate | 宏观利率 | 从未落库 |
| equity/industry | 行业指数/分类 | 从未落库 |
| equity/leader | 龙头股 | 从未落库（龙头排名在 mappings 库 stocks 表内有 ranking 字段） |
| mapping | 见 §3.8 | 空壳，建议删除 |

> 另：`futures/_QUARANTINE_fake_2h_20261201/` 内 36 个 `*_2h.parquet` 是**已隔离的伪造数据**（随机生成，见其 README 与 MANIFEST），严禁使用；`futures/_backup_20261201`(69 文件)、`futures/_backup_weekly_20261201`(36)、`futures/_fix_cn_columns_20261201`(7)、`_backup_extend_20261201`(837) 为过程备份，均不入 git。

---

## 5. 工程支撑目录（根目录职责说明）

| 目录/文件 | 职责 | 备注 |
|---|---|---|
| `docs/` | schema 契约 + 本 catalog | 唯一权威文档 |
| `pipeline/` | 质量门入口 `run_checks.py`（只读校验 5 个契约目录） | 用法见 [pipeline/README.md](../pipeline/README.md) |
| `tests/` | `test_data_quality.py` + `conftest.py`（规则实现，与 run_checks 共用） | pytest 门禁 |
| `scripts/` | 一次性/历史脚本：schema 归一化 2 个 + 检查/修复/下载脚本 + `legacy/` | normalize_*.py 幂等可重跑 |
| `reports/` | 校验报告 `validation_*.txt`、迁移台账 `migration_*.csv`、schema 修复报告 md、`history/` 归档 | 台账必须入库（.gitignore 白名单） |
| `logs/` | 2026-03 旧版 data_check 日志 4 份 | 历史留痕，新的校验输出在 reports/ |
| `futures_research.db` | 见 §3.9 | — |
| 备份区（仓内隔离区） | `D:/My project/cta_research/_backup_extend_20261201/pre_engineering_archive_20261201` 工程化前全量只读快照 | 回滚基线 |

---

## 6. 已知问题治理台账（截至 2026-12-01）

| # | 问题 | 范围（实测） | 状态 | 证据 |
|---|---|---|---|---|
| 1 | 期货 settle 全 NA（契约允许，补 NA 不伪造） | continuous 9 文件 + weekly 36 文件 = 45 文件（交接口径"59"与实测不符，**以实测 45 为准**） | 已登记，是否补数待定 | pyarrow 实测 + migration_futures_20261201.csv |
| 2 | 持仓量同语义冲突 5a 修复 | 64 文件 / 1,731 行；LC_main 2023-07 起长故障窗 657 行 | ✅ 已修复（哨兵 2 行 >80% 跳变均非修复引入） | schema_fix_futures_report.md §4 |
| 3 | 价格一致性历史存量违规 | 2026-12-01 治理终验：全量 1469/1469 PASS，95 条例外全部带证据登记（futures 433 + equity 3,828），余 2 条为 600690 1994 上游原生瑕疵与 000895.SZ 口径混装（见 ⑨） | ✅ 已治理（例外台账制） | validation_*.txt 最新报告 |
| 4 | equity open_interest 全零冗余列 | 1026 文件 / 3,594,476 行全零 | ✅ 已按契约删除 | schema_fix_equity_report.md §3 |
| 5 | futures/weekly main_contract 恒等于品种代码 | 36 文件 | ✅ 已删除 | schema_fix_futures_report.md §2 |
| 6 | equity/weekly 全目录停更（148 文件止于 2026-03） | 148 文件 | ✅ 已补数至 2026-12-01（549/550 成功 + 1 失败见 ⑩） | governance_equity_20261201.md |
| ⑧ | 口径分裂：equity/weekly 存量行为 qfq（东财前复权快照）、equity/daily 主量为 raw；weekly 负价行已按 v1.2 从 daily 重建（49 文件 13,559 行入 raw 空间），未重建的 3,826 行例外登记 | 结构性 | ⚠️ 已披露，回测勿跨口径混算收益；周线全量重建待立项 | governance_equity_20261201.md §5 |
| ⑨ | 000895.SZ_daily 为旧 qfq 快照与 raw 尾部的混装文件（.SZ 后缀批次 13 文件需口径审计）；600690 1994-04-04 为上游原生瑕疵（新浪源逐字相等） | 2 行例外 | ⚠️ 已登记，.SZ 批次审计待立项 | price_exceptions_20261201.csv |
| ⑩ | equity/daily/300803 周线与日线快照口径不一致（中位差 0.08），增量写入中止，唯一失败项 | 1 文件 | ❌ 待专项 | migration_equity 台账 append_failed |
| 7 | equity/daily 98 文件停更（2026-03/04 档） | 98/897 文件 | ❌ 待补数 | pyarrow 实测 |
| 8 | 质量门当前结论 | 5 契约目录 1,469 文件：1,358 PASS / 111 FAIL（退出码 1） | 违规明细见问题 3 | validation_20261201_211142.txt |

> 治理约定：任何修复必须对照仓外只读备份逐字节验证、写入 `reports/migration_*.csv` 台账、不伪造数据（缺即 NA），并重跑质量门留档。
