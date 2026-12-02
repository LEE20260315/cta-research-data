# 期货数据 Schema 规范化报告（futures/）

- 执行脚本：`scripts/normalize_futures_schema.py`（幂等，可重复执行）
- 权威契约：`docs/schema_contract.md`（2026-12-01；冲突处置依据 v1.1 规则 5a）
- 契约标准列：`date, open, high, low, close, volume, open_interest, settle`（顺序固定）

## 1. 处理规模

| 目录 | parquet 文件数 | 一轮结构变更 | 二轮 5a 修复 |
|---|---|---|---|
| futures/continuous/ | 84 | 84 | 64 |
| futures/weekly/ | 36 | 36 | 0 |
| futures/continuous_shfe_adj/ | 0 | 0 | 0 |
| **合计** | **120** | **120** | **64** |

### continuous_shfe_adj/ 说明

该目录当前仅含 `README.md`（SHFE 口径复权序列的设计文档），
**无任何 parquet 文件**，无需亦未做 schema 改动。若日后生成
`*_main_adj.parquet`，其含 `contract/adj_back/adj_fwd` 等契约外列，
是否纳入标准列需先修订契约再处理，本脚本未触碰该目录数据。

## 2. 原 schema 变体 -> 统一结果（一轮迁移）

处理前 7 种（continuous）+ 2 种（weekly）列结构，全部统一为契约 8 列：

| 原 schema 变体（按列名） | 文件数 | 统一动作 |
|---|---|---|
| `date,open,high,low,close,volume,open_interest,hold,settle` | 58 | hold 并入 open_interest（逐行比对后删 hold）；settle 保留 |
| `date,open,high,low,close,volume,持仓量,动态结算价` | 8 | 持仓量→open_interest、动态结算价→settle 重命名 |
| `date,open,high,low,close,volume,open_interest` | 6 | 补 settle=NA |
| `date,…,持仓量,动态结算价,hold,settle,open_interest` | 3 | 三源合并：比对后保留 open_interest/settle，删冗余源列 |
| `date,symbol,open,high,low,close,volume` | 3 | 删 symbol；补 settle=NA |
| `date,open,high,low,close,volume,hold,settle,symbol` | 3 | hold→open_interest；删 symbol |
| `date,open,high,low,close,volume,open_interest,hold,settle,symbol` | 3 | hold 并入 open_interest；删 symbol |
| `date,open,high,low,close,volume,open_interest,main_contract`（weekly 35 个） | 35 | 删 main_contract（36 文件中恒等于品种代码）；补 settle=NA |
| `date,open,high,low,close,volume,main_contract`（weekly 1 个 IO_weekly） | 1 | 删 main_contract；补 open_interest=NA、settle=NA |

处理后当前实存列结构变体数：**1**（PASS：仅契约标准列一种）

## 3. 一轮变更与冲突统计（依据迁移日志）

迁移日志共 253 条记录（reports/migration_futures_20261201.csv，追加式）：

| action | 次数 | 说明 |
|---|---|---|
| cast | 9 | date 类型转换为 datetime64[ns] |
| conflict_fixed | 64 | 二轮：规则 5a 冲突行修复（0 vs >0 取正值方） |
| drop | 45 | 冗余列删除（symbol/main_contract 等） |
| merge | 67 | 同语义双列比对后保留契约英文列并删冗余源列 |
| na | 49 | 缺失契约列补 NA（不伪造数据） |
| rename | 19 | 中文/别名列重命名为契约列 |

- 一轮同语义双列冲突：**64 个文件**存在非零冲突，非零冲突样本合计 **1731 行**（其余比对均为 0 冲突）。
  - 其中 0/NA vs >0 的 **0 行**已按契约 v1.1 规则 5a 于二轮修复（见第 4 节）。
- settle=NA_added 共 45 个文件（weekly 全部 36 个 + continuous 9 个）。

## 4. 二次迁移（契约规则 5a · 冲突行修复）

- 依据：契约 v1.1 规则 5a——冲突行（双方非 NA 且不一致）中一方 0/NA、另一方 >0，取**正值方**；
  双方均 >0 且不等 → 维持英文列。修复值取自只读备份的 持仓量/hold/动态结算价 原值，不伪造、不外推。
- 范围口径：以备份 vs 当前 diff 精确圈定，仅 "英文列=0 vs 源列>0" 的冲突行受影响；
  无冲突文件未重写（幂等跳过），一轮日志记录原样保留、二轮条目追加。

### 4.1 修复规模：**64 个文件，1731 行**

| 文件 | 列 | 修复行数 | resolved_from | 双正不等余量(维持英文列) | 5a 可修复剩余 |
|---|---|---|---|---|---|
| futures/continuous/AG_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/AL_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/AO_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/AP_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/AU_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/A_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/BB_main.parquet | open_interest | 6 | hold | 0 | 0 |
| futures/continuous/BC_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/BU_main.parquet | open_interest | 2 | 持仓量 | 0 | 0 |
| futures/continuous/B_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/CF_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/CJ_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/CS_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/CU_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/C_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/EB_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/EG_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/FB_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/FG_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/FU_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/HC_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/IC_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/IF_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/IH_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/IM_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/I_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/JD_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/JM_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/J_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/LC_main.parquet | open_interest | 657 | hold | 0 | 0 |
| futures/continuous/LH_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/LU_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/L_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/MA_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/M_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/NI_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/NR_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/OI_main.parquet | open_interest | 2 | 持仓量 | 0 | 0 |
| futures/continuous/PB_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/PG_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/PK_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/PP_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/P_main.parquet | open_interest | 2 | 持仓量 | 0 | 0 |
| futures/continuous/RB_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/RM_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/RU_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/SA_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/SC_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/SF_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/SI_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/SM_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/SN_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/SP_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/SR_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/SS_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/TA_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/TF_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/TL_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/TS_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/T_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/UR_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/V_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/Y_main.parquet | open_interest | 18 | hold | 0 | 0 |
| futures/continuous/ZN_main.parquet | open_interest | 18 | hold | 0 | 0 |

- 修复后冲突余量：5a 可修复（0 vs >0）剩余 **0 行**（应为 0）；
- 双方均 >0 且不等的行 **0 行，保持不变**（第一轮即为 0，按规则 5/5a 维持英文列）；
- 英文列历史 NA 且源列 >0 的行共 **8247 行：不属冲突行**（规则 5 冲突定义=非 NA 处不一致），
  系英文列未覆盖期的取数口径差异，维持 NA 未回填，特此披露。

### 4.2 质量哨兵（修复行 |ΔOI/OI| 日环比）

- 可计算环比的修复行 1728 行（另有 3 行因文件首行/前值 0-NA 无法计算）；
- 日环比中位数 ≈ 3.1%，P95 ≈ 35.9%，属持仓量自然日度波动；
- **跳变 >80% 的修复行：2 行**。

| 文件 | date | 前值 | 修复后 | 日环比 | 源列前一日值 | 源列自身环比 | 判定 |
|---|---|---|---|---|---|---|---|
| futures/continuous/LC_main.parquet | 2023-07-21 | 1 | 5854 | 585300.0% | — | 前值为英文列早期稀疏值 |
| futures/continuous/LC_main.parquet | 2024-06-27 | 40943 | 142021 | 246.87% | 40943（环比 246.87%） | 源数据固有跳变，非修复引入（修复值=备份源列原值） |

判定说明：两处 >80% 跳变均非修复引入——修复值逐字节等于备份源列（hold）原值；
LC_main 2024-06-27 的 3.5 倍跳变在源列 hold 自身同样存在（40943→142021，次日 151305 连续），
属真实行情/换月动态；LC_main 2023-07-21 的极端环比源于前值 1 系英文列早期稀疏垃圾值（非 0 故不在 5a 修复范围）。
**无修复引入异常，无需回滚任何行。**

- 另有 3 行无法计算环比（前一日为英文列历史 NA）：
  - `futures/continuous/BU_main.parquet` open_interest @ 2026-04-08
  - `futures/continuous/OI_main.parquet` open_interest @ 2026-04-08
  - `futures/continuous/P_main.parquet` open_interest @ 2026-04-08

## 5. 验证证据（逐文件）

重写前后行数严格相等、date 范围相等、各列按契约规则 5a 期望值逐行对照备份相等；
以下为处理后逐文件证据（脚本运行时同步打印）：

| 文件 | 行数 | date 最小 | date 最大 | 契约符合 |
|---|---|---|---|---|
| futures/continuous/AG_main.parquet | 3542 | 2012-05-10 | 2026-11-30 | PASS |
| futures/continuous/AL_main.parquet | 5328 | 2005-01-04 | 2026-11-30 | PASS |
| futures/continuous/AO_main.parquet | 836 | 2023-06-19 | 2026-11-30 | PASS |
| futures/continuous/AP_main.parquet | 2162 | 2017-12-22 | 2026-11-30 | PASS |
| futures/continuous/AU_main.parquet | 4601 | 2008-01-09 | 2026-11-30 | PASS |
| futures/continuous/A_main.parquet | 5328 | 2005-01-04 | 2026-11-30 | PASS |
| futures/continuous/BB_main.parquet | 1427 | 2013-12-06 | 2026-11-30 | PASS |
| futures/continuous/BC_main.parquet | 1462 | 2020-11-19 | 2026-11-30 | PASS |
| futures/continuous/BU_main.parquet | 2895 | 2015-01-05 | 2026-11-30 | PASS |
| futures/continuous/B_main.parquet | 4533 | 2007-08-27 | 2026-11-30 | PASS |
| futures/continuous/CF_main.parquet | 5329 | 2005-01-04 | 2026-11-30 | PASS |
| futures/continuous/CJ_main.parquet | 1838 | 2019-05-06 | 2026-11-30 | PASS |
| futures/continuous/CS_main.parquet | 2899 | 2014-12-22 | 2026-11-30 | PASS |
| futures/continuous/CU_main.parquet | 5328 | 2005-01-04 | 2026-11-30 | PASS |
| futures/continuous/CU_main_real.parquet | 5153 | 2005-01-04 | 2026-03-13 | PASS |
| futures/continuous/CY_main.parquet | 2216 | 2017-08-23 | 2026-11-30 | PASS |
| futures/continuous/C_main.parquet | 5325 | 2005-01-04 | 2026-11-30 | PASS |
| futures/continuous/EB_main.parquet | 1738 | 2019-09-26 | 2026-11-30 | PASS |
| futures/continuous/EG_main.parquet | 1932 | 2018-12-10 | 2026-11-30 | PASS |
| futures/continuous/FB_main.parquet | 2829 | 2013-12-06 | 2026-11-30 | PASS |
| futures/continuous/FG_main.parquet | 3388 | 2012-12-03 | 2026-11-30 | PASS |
| futures/continuous/FU_main.parquet | 5303 | 2005-01-04 | 2026-11-30 | PASS |
| futures/continuous/HC_main.parquet | 3090 | 2014-03-21 | 2026-11-30 | PASS |
| futures/continuous/IC_main.parquet | 2394 | 2017-01-17 | 2026-11-30 | PASS |
| futures/continuous/IF_main.parquet | 2394 | 2017-01-17 | 2026-11-30 | PASS |
| futures/continuous/IH_main.parquet | 2394 | 2017-01-17 | 2026-11-30 | PASS |
| futures/continuous/IM_main.parquet | 1056 | 2022-07-22 | 2026-11-30 | PASS |
| futures/continuous/IO_main.parquet | 2970 | 2013-10-18 | 2025-12-31 | PASS |
| futures/continuous/I_main.parquet | 3189 | 2013-10-18 | 2026-11-30 | PASS |
| futures/continuous/JD_main.parquet | 3175 | 2013-11-08 | 2026-11-30 | PASS |
| futures/continuous/JM_main.parquet | 3321 | 2013-03-22 | 2026-11-30 | PASS |
| futures/continuous/JR_main.parquet | 961 | 2015-01-08 | 2022-12-30 | PASS |
| futures/continuous/J_main.parquet | 3793 | 2011-04-15 | 2026-11-30 | PASS |
| futures/continuous/J_main_real.parquet | 3618 | 2011-04-15 | 2026-03-13 | PASS |
| futures/continuous/LC_main.parquet | 1753 | 2014-07-08 | 2026-11-30 | PASS |
| futures/continuous/LH_main.parquet | 1427 | 2021-01-08 | 2026-11-30 | PASS |
| futures/continuous/LR_main.parquet | 818 | 2015-01-05 | 2022-06-29 | PASS |
| futures/continuous/LU_main.parquet | 1562 | 2020-06-22 | 2026-11-30 | PASS |
| futures/continuous/L_main.parquet | 4703 | 2007-07-31 | 2026-11-30 | PASS |
| futures/continuous/MA.parquet | 2743 | 2014-12-24 | 2026-04-21 | PASS |
| futures/continuous/MA_main.parquet | 2892 | 2014-12-24 | 2026-11-30 | PASS |
| futures/continuous/M_main.parquet | 5331 | 2005-01-04 | 2026-11-30 | PASS |
| futures/continuous/M_main_real.parquet | 5156 | 2005-01-04 | 2026-03-13 | PASS |
| futures/continuous/NI_main.parquet | 2840 | 2015-03-27 | 2026-11-30 | PASS |
| futures/continuous/NR_main.parquet | 1770 | 2019-08-12 | 2026-11-30 | PASS |
| futures/continuous/OI_main.parquet | 2885 | 2015-01-05 | 2026-11-30 | PASS |
| futures/continuous/PB_main.parquet | 3811 | 2011-03-24 | 2026-11-30 | PASS |
| futures/continuous/PF_main.parquet | 1490 | 2020-10-12 | 2026-11-30 | PASS |
| futures/continuous/PG_main.parquet | 1618 | 2020-03-30 | 2026-11-30 | PASS |
| futures/continuous/PK_main.parquet | 1411 | 2021-02-01 | 2026-11-30 | PASS |
| futures/continuous/PM_main.parquet | 160 | 2019-03-27 | 2022-06-23 | PASS |
| futures/continuous/PP_main.parquet | 3100 | 2014-02-28 | 2026-11-30 | PASS |
| futures/continuous/P_main.parquet | 2890 | 2015-01-05 | 2026-11-30 | PASS |
| futures/continuous/RB_main.parquet | 4292 | 2009-03-27 | 2026-11-30 | PASS |
| futures/continuous/RI_main.parquet | 1045 | 2015-01-05 | 2022-06-30 | PASS |
| futures/continuous/RM.parquet | 3225 | 2012-12-28 | 2026-04-21 | PASS |
| futures/continuous/RM_main.parquet | 3374 | 2012-12-28 | 2026-11-30 | PASS |
| futures/continuous/RR_main.parquet | 1766 | 2019-08-16 | 2026-11-30 | PASS |
| futures/continuous/RS_main.parquet | 2321 | 2015-01-05 | 2026-11-30 | PASS |
| futures/continuous/RU_main.parquet | 5326 | 2005-01-04 | 2026-11-30 | PASS |
| futures/continuous/SAH_main.parquet | 2871 | 2014-03-21 | 2025-12-31 | PASS |
| futures/continuous/SA_main.parquet | 1692 | 2019-12-06 | 2026-11-30 | PASS |
| futures/continuous/SC_main.parquet | 2106 | 2018-03-26 | 2026-11-30 | PASS |
| futures/continuous/SF_main.parquet | 2959 | 2014-08-12 | 2026-11-30 | PASS |
| futures/continuous/SI_main.parquet | 953 | 2022-12-22 | 2026-11-30 | PASS |
| futures/continuous/SM_main.parquet | 2942 | 2014-08-12 | 2026-11-30 | PASS |
| futures/continuous/SN_main.parquet | 2840 | 2015-03-27 | 2026-11-30 | PASS |
| futures/continuous/SP_main.parquet | 1941 | 2018-11-27 | 2026-11-30 | PASS |
| futures/continuous/SR_main.parquet | 5072 | 2006-01-12 | 2026-11-30 | PASS |
| futures/continuous/SR_main_real.parquet | 4897 | 2006-01-12 | 2026-03-13 | PASS |
| futures/continuous/SS_main.parquet | 1739 | 2019-09-25 | 2026-11-30 | PASS |
| futures/continuous/SX_main.parquet | 1943 | 2017-12-22 | 2025-12-31 | PASS |
| futures/continuous/TA.parquet | 3317 | 2012-08-13 | 2026-04-21 | PASS |
| futures/continuous/TA_main.parquet | 4846 | 2006-12-19 | 2026-11-30 | PASS |
| futures/continuous/TF_main.parquet | 2394 | 2017-01-17 | 2026-11-30 | PASS |
| futures/continuous/TL_main.parquet | 874 | 2023-04-21 | 2026-11-30 | PASS |
| futures/continuous/TS_main.parquet | 2008 | 2018-08-17 | 2026-11-30 | PASS |
| futures/continuous/T_main.parquet | 2394 | 2017-01-17 | 2026-11-30 | PASS |
| futures/continuous/UR_main.parquet | 1771 | 2019-08-09 | 2026-11-30 | PASS |
| futures/continuous/V_main.parquet | 4249 | 2009-05-25 | 2026-11-30 | PASS |
| futures/continuous/WH_main.parquet | 1764 | 2015-01-05 | 2023-02-28 | PASS |
| futures/continuous/Y_main.parquet | 5074 | 2006-01-09 | 2026-11-30 | PASS |
| futures/continuous/ZC_main.parquet | 1760 | 2015-05-26 | 2022-12-30 | PASS |
| futures/continuous/ZN_main.parquet | 4791 | 2007-03-26 | 2026-11-30 | PASS |
| futures/weekly/AL_weekly.parquet | 1117 | 2005-01-07 | 2026-12-04 | PASS |
| futures/weekly/AO_weekly.parquet | 178 | 2023-06-23 | 2026-12-04 | PASS |
| futures/weekly/AP_weekly.parquet | 459 | 2017-12-22 | 2026-12-04 | PASS |
| futures/weekly/A_weekly.parquet | 1119 | 2005-01-07 | 2026-12-04 | PASS |
| futures/weekly/CF_weekly.parquet | 1118 | 2005-01-07 | 2026-12-04 | PASS |
| futures/weekly/CS_weekly.parquet | 612 | 2014-12-26 | 2026-12-04 | PASS |
| futures/weekly/FG_weekly.parquet | 718 | 2012-12-07 | 2026-12-04 | PASS |
| futures/weekly/HC_weekly.parquet | 652 | 2014-03-21 | 2026-12-04 | PASS |
| futures/weekly/IF_weekly.parquet | 506 | 2017-01-20 | 2026-12-04 | PASS |
| futures/weekly/IH_weekly.parquet | 506 | 2017-01-20 | 2026-12-04 | PASS |
| futures/weekly/IO_weekly.parquet | 628 | 2013-10-18 | 2026-01-02 | PASS |
| futures/weekly/I_weekly.parquet | 675 | 2013-10-18 | 2026-12-04 | PASS |
| futures/weekly/JD_weekly.parquet | 671 | 2013-11-08 | 2026-12-04 | PASS |
| futures/weekly/JM_weekly.parquet | 705 | 2013-03-22 | 2026-12-04 | PASS |
| futures/weekly/J_weekly.parquet | 802 | 2011-04-15 | 2026-12-04 | PASS |
| futures/weekly/LH_weekly.parquet | 303 | 2021-01-08 | 2026-12-04 | PASS |
| futures/weekly/LU_weekly.parquet | 331 | 2020-06-26 | 2026-12-04 | PASS |
| futures/weekly/L_weekly.parquet | 990 | 2007-08-03 | 2026-12-04 | PASS |
| futures/weekly/MA_weekly.parquet | 612 | 2014-12-26 | 2026-12-04 | PASS |
| futures/weekly/NI_weekly.parquet | 599 | 2015-03-27 | 2026-12-04 | PASS |
| futures/weekly/NR_weekly.parquet | 375 | 2019-08-16 | 2026-12-04 | PASS |
| futures/weekly/PB_weekly.parquet | 804 | 2011-03-25 | 2026-12-04 | PASS |
| futures/weekly/PP_weekly.parquet | 655 | 2014-02-28 | 2026-12-04 | PASS |
| futures/weekly/RB_weekly.parquet | 907 | 2009-03-27 | 2026-12-04 | PASS |
| futures/weekly/RM_weekly.parquet | 715 | 2012-12-28 | 2026-12-04 | PASS |
| futures/weekly/RR_weekly.parquet | 375 | 2019-08-16 | 2026-12-04 | PASS |
| futures/weekly/RU_weekly.parquet | 1117 | 2005-01-07 | 2026-12-04 | PASS |
| futures/weekly/SF_weekly.parquet | 630 | 2014-08-15 | 2026-12-04 | PASS |
| futures/weekly/SM_weekly.parquet | 629 | 2014-08-15 | 2026-12-04 | PASS |
| futures/weekly/SN_weekly.parquet | 600 | 2015-03-27 | 2026-12-04 | PASS |
| futures/weekly/SP_weekly.parquet | 411 | 2018-11-30 | 2026-12-04 | PASS |
| futures/weekly/SR_weekly.parquet | 1067 | 2006-01-13 | 2026-12-04 | PASS |
| futures/weekly/SS_weekly.parquet | 369 | 2019-09-27 | 2026-12-04 | PASS |
| futures/weekly/TF_weekly.parquet | 506 | 2017-01-20 | 2026-12-04 | PASS |
| futures/weekly/TS_weekly.parquet | 425 | 2018-08-17 | 2026-12-04 | PASS |
| futures/weekly/T_weekly.parquet | 506 | 2017-01-20 | 2026-12-04 | PASS |

契约符合：**120/120**

## 6. 异常文件清单

- 无。一轮与二轮迁移的基线校验与复核全部通过，无回滚；
  continuous_shfe_adj/ 仅有 README.md，无数据文件需处理。

## 7. 边界声明

- 未触碰 equity/、stock/、根目录文件、备份目录、futures/ 下其他子目录。
- 未执行 git commit（由审核人统一提交）。
- 迁移日志为追加式：一轮 189 条记录原样保留，二轮 conflict_fixed 条目追加在后。
- 回滚方式：整文件回退备份 `cta_research/_backup_extend_20261201/pre_engineering_archive_20261201` 对应路径。
- 与 `pipeline/run_checks.py` 的关系：该检查器对我范围内的 FAIL 全部为
  price.high_ge_max_oc / price.low_le_min_oc / price.high_ge_low 等 **OHLC 价格一致性历史存量问题**
  （涉案行 OHLC 与备份逐字节一致，非本轮迁移引入；契约无价格修复规则，需另行立项处理）；
  **schema/列结构类检查 0 FAIL**，本迁移产物全部通过。
