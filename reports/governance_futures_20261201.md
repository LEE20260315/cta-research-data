# 期货系数据治理报告（settle 回填 · 价格存量违规清洗）

- 执行时间：2026-12-01 22:22:23
- 执行脚本：`scripts/govern_futures.py`（`--dry-run` 可只探测）
- 权威契约：`docs/schema_contract.md` v1.2（5a 聚合规则与价格例外台账机制）
- 数据源：akshare `futures_main_sina`（新浪主力连续，与 legacy `scripts/legacy/download_all.py` 同源；已验证当前返回含 动态结算价 字段）
- 迁移台账：`reports/migration_futures_20261201.csv`（只追加，既有 253 条未改动，本次追加 45 条）
- 价格例外台账：`reports/price_exceptions_20261201.csv`（期货系条目，只追加，本次追加 433 条）

## 1. settle 回填（continuous，仅 settle 全 NA 文件）

| 文件 | 源 | 回填行数 | 源0/NA保持 | 源无该日期保持 | 仍NA | 总行数 |
|---|---|---|---|---|---|---|
| futures/continuous/CU_main_real.parquet | sina:CU0 | 3789 | 1364 | 0 | 1364 | 5153 |
| futures/continuous/IO_main.parquet | unavailable | 0 | 0 | 2970 | 2970 | 2970 |
| futures/continuous/J_main_real.parquet | sina:J0 | 3416 | 202 | 0 | 202 | 3618 |
| futures/continuous/M_main_real.parquet | sina:M0 | 3567 | 1589 | 0 | 1589 | 5156 |
| futures/continuous/RR_main.parquet | sina:RR0 | 1655 | 111 | 0 | 111 | 1766 |
| futures/continuous/SAH_main.parquet | unavailable | 0 | 0 | 2871 | 2871 | 2871 |
| futures/continuous/SR_main_real.parquet | sina:SR0 | 3819 | 1078 | 0 | 1078 | 4897 |
| futures/continuous/SX_main.parquet | unavailable | 0 | 0 | 1943 | 1943 | 1943 |
| futures/continuous/ZC_main.parquet | sina:ZC0 | 1757 | 3 | 0 | 3 | 1760 |
| **合计** | | **18003** | | | **12131** | |

说明：源（sina 动态结算价）对早期日期返回 0，视为缺失保持 NA（0 不是有效结算价，写入即伪造）；源接口不可得的品种（IO/SAH/SX 无新浪主力连续代码）整文件保持 NA。

## 2. settle 聚合（weekly，契约 v1.2 aggregate_from_daily）

口径：weekly 行的 settle = 同品种日线在该周 W-FRI 周期（周六~周五）内最后一个非 NA 的 settle。该口径与既有 weekly OHLCV 的聚合口径完全一致（已用 A/TF/SM/CF 四文件复核：重算 OHLCV 与现文件逐行相等）。

| 文件 | 日线源 | 回填行数 | 仍NA | 总行数 |
|---|---|---|---|---|
| futures/weekly/AL_weekly.parquet | continuous/AL_main | 38 | 1079 | 1117 |
| futures/weekly/AO_weekly.parquet | continuous/AO_main | 38 | 140 | 178 |
| futures/weekly/AP_weekly.parquet | continuous/AP_main | 38 | 421 | 459 |
| futures/weekly/A_weekly.parquet | continuous/A_main | 38 | 1081 | 1119 |
| futures/weekly/CF_weekly.parquet | continuous/CF_main | 38 | 1080 | 1118 |
| futures/weekly/CS_weekly.parquet | continuous/CS_main | 38 | 574 | 612 |
| futures/weekly/FG_weekly.parquet | continuous/FG_main | 38 | 680 | 718 |
| futures/weekly/HC_weekly.parquet | continuous/HC_main | 38 | 614 | 652 |
| futures/weekly/IF_weekly.parquet | continuous/IF_main | 0 | 506 | 506 |
| futures/weekly/IH_weekly.parquet | continuous/IH_main | 0 | 506 | 506 |
| futures/weekly/IO_weekly.parquet | continuous/IO_main | 0 | 628 | 628 |
| futures/weekly/I_weekly.parquet | continuous/I_main | 38 | 637 | 675 |
| futures/weekly/JD_weekly.parquet | continuous/JD_main | 38 | 633 | 671 |
| futures/weekly/JM_weekly.parquet | continuous/JM_main | 38 | 667 | 705 |
| futures/weekly/J_weekly.parquet | continuous/J_main | 38 | 764 | 802 |
| futures/weekly/LH_weekly.parquet | continuous/LH_main | 38 | 265 | 303 |
| futures/weekly/LU_weekly.parquet | continuous/LU_main | 38 | 293 | 331 |
| futures/weekly/L_weekly.parquet | continuous/L_main | 38 | 952 | 990 |
| futures/weekly/MA_weekly.parquet | continuous/MA_main | 38 | 574 | 612 |
| futures/weekly/NI_weekly.parquet | continuous/NI_main | 38 | 561 | 599 |
| futures/weekly/NR_weekly.parquet | continuous/NR_main | 38 | 337 | 375 |
| futures/weekly/PB_weekly.parquet | continuous/PB_main | 38 | 766 | 804 |
| futures/weekly/PP_weekly.parquet | continuous/PP_main | 38 | 617 | 655 |
| futures/weekly/RB_weekly.parquet | continuous/RB_main | 38 | 869 | 907 |
| futures/weekly/RM_weekly.parquet | continuous/RM_main | 38 | 677 | 715 |
| futures/weekly/RR_weekly.parquet | continuous/RR_main | 357 | 18 | 375 |
| futures/weekly/RU_weekly.parquet | continuous/RU_main | 38 | 1079 | 1117 |
| futures/weekly/SF_weekly.parquet | continuous/SF_main | 38 | 592 | 630 |
| futures/weekly/SM_weekly.parquet | continuous/SM_main | 38 | 591 | 629 |
| futures/weekly/SN_weekly.parquet | continuous/SN_main | 38 | 562 | 600 |
| futures/weekly/SP_weekly.parquet | continuous/SP_main | 38 | 373 | 411 |
| futures/weekly/SR_weekly.parquet | continuous/SR_main | 38 | 1029 | 1067 |
| futures/weekly/SS_weekly.parquet | continuous/SS_main | 38 | 331 | 369 |
| futures/weekly/TF_weekly.parquet | continuous/TF_main | 0 | 506 | 506 |
| futures/weekly/TS_weekly.parquet | continuous/TS_main | 0 | 425 | 425 |
| futures/weekly/T_weekly.parquet | continuous/T_main | 0 | 506 | 506 |
| **合计** | | **1459** | **21933** | |

说明：日线的 settle 存量本身仅覆盖各品种 2026-03-16 起的上游切换窗口（历史行为 NA，非本轮任务范围），故 weekly 可聚合行数有限；IO_weekly 对应日线 settle 全 NA、RR_weekly 在阶段 1 回填后有据可聚；CFFEX 五品种（IF/IH/TF/TS/T）日线存量 settle 为 0 值而非有效结算价，聚合拒绝 0 值（0 不是有效结算价，写入即伪值），故对应 weekly 保持 NA。

## 3. 价格存量违规处置

- 违规行合计：432 行（continuous 35 文件 + weekly 6 文件）
- 修复（price_fix，逐行定点替换违规字段）：**0 行**
- 例外（源复现同样违规 source_refetch_same）：391 行
- 例外（源不可得 source_unavailable）：41 行

| 规则 | 修复 | 例外(源复现) | 例外(源不可得) |
|---|---|---|---|
| high_ge_low | 0 | 1 | 0 |
| high_ge_max_oc | 0 | 226 | 16 |
| low_le_min_oc | 0 | 165 | 25 |

处置判定：违规字段候选值取自源行同字段（high_ge_low 先试 high 再试 low）；替换须使整行满足全部 OHLC 约束（high>=low、high>=max(open,close)、low<=min(open,close)）才落地，否则整行不动并登记例外——不做部分修复，保证台账与数据一一对应。

## 4. 终验

- 120 文件行数不变 / date 范围不变 / dtype 不变：**PASS**（120 文件逐文件核验）
- 逐格比对（改前内存快照 vs 终态磁盘）：除登记的替换单元格外全部一致：**PASS**
- 残余价格违规 433 条（按 file+rule+date）→ 全部登记于例外台账，质量门降级 EXCEPTED：**PASS**
- 台账完整性：追加前后既有 253 条记录字节级一致（前缀 sha 校验）。

## 5. 例外台账（本次登记条目）

| file | date | rule | source_value | evidence |
|---|---|---|---|---|
| futures/continuous/AL_main.parquet | 2006-01-04 | low_le_min_oc | 19300 | source_refetch_same |
| futures/continuous/AL_main.parquet | 2006-12-06 | high_ge_max_oc | 20260 | source_refetch_same |
| futures/continuous/AL_main.parquet | 2006-12-22 | high_ge_max_oc | 20080 | source_refetch_same |
| futures/continuous/AL_main.parquet | 2007-03-27 | high_ge_max_oc | 19470 | source_refetch_same |
| futures/continuous/A_main.parquet | 2006-07-04 | low_le_min_oc | 3512 | source_refetch_same |
| futures/continuous/A_main.parquet | 2006-12-06 | high_ge_max_oc | 2957 | source_refetch_same |
| futures/continuous/A_main.parquet | 2007-04-10 | high_ge_max_oc | 3349 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-11-17 | high_ge_max_oc | 82 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-11-18 | high_ge_max_oc | 82 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-11-19 | high_ge_max_oc | 82 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-11-20 | high_ge_max_oc | 82 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-12-23 | low_le_min_oc | 82.55 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-12-24 | low_le_min_oc | 82.55 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-12-28 | high_ge_max_oc | 77.9 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-12-30 | high_ge_max_oc | 81.9 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-04-25 | high_ge_max_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-04-26 | high_ge_max_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-04-27 | low_le_min_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-04-28 | low_le_min_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-05 | low_le_min_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-06 | low_le_min_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-09 | low_le_min_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-10 | low_le_min_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-11 | low_le_min_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-12 | high_ge_max_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-13 | high_ge_max_oc | 76.3 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-07-14 | high_ge_max_oc | 92.95 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-07-22 | high_ge_max_oc | 90.65 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-08-05 | low_le_min_oc | 92.65 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-08-31 | high_ge_max_oc | 94.65 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-10-19 | low_le_min_oc | 97.1 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-01-10 | high_ge_max_oc | 103.6 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-01-18 | low_le_min_oc | 130 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-01-19 | low_le_min_oc | 130 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-01-20 | low_le_min_oc | 130 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-05-19 | high_ge_max_oc | 99.05 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-06-30 | low_le_min_oc | 120.15 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2018-04-03 | high_ge_max_oc | 124 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2018-04-11 | high_ge_max_oc | 124.95 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2018-08-10 | high_ge_max_oc | 146.5 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2018-10-19 | high_ge_max_oc | 96 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2019-02-12 | low_le_min_oc | 142.5 | source_refetch_same |
| futures/continuous/BB_main.parquet | 2019-03-13 | low_le_min_oc | 170.1 | source_refetch_same |
| futures/continuous/BU_main.parquet | 2023-08-28 | low_le_min_oc | 3735 | source_refetch_same |
| futures/continuous/B_main.parquet | 2008-03-19 | low_le_min_oc | 4851 | source_refetch_same |
| futures/continuous/B_main.parquet | 2011-07-22 | low_le_min_oc | 4895 | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-07-15 | low_le_min_oc | 3970 | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-07-28 | high_ge_max_oc | 3800 | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-09-04 | low_le_min_oc | 3550 | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-09-05 | high_ge_max_oc | 3550 | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-09-12 | high_ge_max_oc | 3401 | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-09-17 | low_le_min_oc | 3450 | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-09-19 | low_le_min_oc | 3450 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-01-08 | high_ge_max_oc | 3316 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-09-14 | high_ge_max_oc | 2920 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-09-29 | high_ge_max_oc | 3100 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-09-30 | high_ge_max_oc | 3100 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-10-01 | high_ge_max_oc | 3100 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-11-05 | low_le_min_oc | 3164 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-12-02 | high_ge_max_oc | 3220 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-12-07 | high_ge_max_oc | 3220 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-12-08 | high_ge_max_oc | 3220 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-12-09 | high_ge_max_oc | 3220 | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-12-31 | high_ge_max_oc | 3250 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-01-06 | high_ge_max_oc | 3156 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-01-08 | high_ge_max_oc | 3178 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-03-23 | high_ge_max_oc | 3152 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-03-25 | high_ge_max_oc | 3150 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-03-28 | high_ge_max_oc | 3150 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-03-31 | high_ge_max_oc | 3150 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-04-01 | high_ge_max_oc | 3150 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-04-11 | high_ge_max_oc | 3130 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-04-12 | high_ge_max_oc | 3130 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-05-11 | high_ge_max_oc | 3400 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-05-12 | high_ge_max_oc | 3400 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-05-13 | high_ge_max_oc | 3400 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-07-06 | low_le_min_oc | 3929 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-07-27 | high_ge_max_oc | 3869 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-09-05 | low_le_min_oc | 3742 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-09-06 | low_le_min_oc | 3742 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-10-19 | high_ge_max_oc | 3701 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-11-25 | low_le_min_oc | 3940 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-11-28 | low_le_min_oc | 3940 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-11-29 | low_le_min_oc | 3940 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-11-30 | low_le_min_oc | 3940 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-01 | low_le_min_oc | 3940 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-02 | low_le_min_oc | 3940 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-05 | low_le_min_oc | 3940 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-06 | low_le_min_oc | 3940 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-07 | high_ge_max_oc | 4086 | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-14 | low_le_min_oc | 3940 | source_refetch_same |
| futures/continuous/B_main.parquet | 2017-01-11 | high_ge_max_oc | 3950 | source_refetch_same |
| futures/continuous/B_main.parquet | 2017-02-20 | high_ge_max_oc | 4000 | source_refetch_same |
| futures/continuous/B_main.parquet | 2017-02-21 | high_ge_max_oc | 4000 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-09-22 | low_le_min_oc | 14290 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-09-28 | low_le_min_oc | 14560 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-09-29 | low_le_min_oc | 14650 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-09-30 | low_le_min_oc | 14790 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-03 | low_le_min_oc | 14790 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-04 | low_le_min_oc | 14790 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-05 | low_le_min_oc | 14790 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-06 | low_le_min_oc | 14790 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-07 | low_le_min_oc | 14790 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-10 | low_le_min_oc | 14790 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-11 | low_le_min_oc | 14790 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-12 | low_le_min_oc | 14790 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-13 | low_le_min_oc | 15430 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-14 | low_le_min_oc | 15430 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-01-04 | low_le_min_oc | 15260 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-09-27 | low_le_min_oc | 13495 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-09-29 | high_ge_max_oc | 13540 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-09 | high_ge_max_oc | 13425 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-11 | high_ge_max_oc | 13335 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-12 | high_ge_max_oc | 13235 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-13 | low_le_min_oc | 13220 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-17 | low_le_min_oc | 13275 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-19 | high_ge_max_oc | 13295 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-20 | low_le_min_oc | 13270 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-24 | low_le_min_oc | 13420 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-25 | high_ge_max_oc | 13480 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-31 | high_ge_max_oc | 13375 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-11-03 | low_le_min_oc | 13375 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-11-07 | low_le_min_oc | 13435 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-11-08 | high_ge_max_oc | 13460 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-12-13 | high_ge_max_oc | 14215 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2007-03-27 | high_ge_max_oc | 13700 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2007-05-11 | high_ge_max_oc | 13165 | source_refetch_same |
| futures/continuous/CF_main.parquet | 2007-07-10 | high_ge_max_oc | 15140 | source_refetch_same |
| futures/continuous/CU_main.parquet | 2006-12-06 | high_ge_max_oc | 65070 | source_refetch_same |
| futures/continuous/CU_main.parquet | 2006-12-22 | high_ge_max_oc | 59250 | source_refetch_same |
| futures/continuous/CU_main_real.parquet | 2006-12-06 | high_ge_max_oc | 65070 | source_refetch_same |
| futures/continuous/CU_main_real.parquet | 2006-12-22 | high_ge_max_oc | 59250 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2015-06-26 | high_ge_max_oc | 48 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2015-09-10 | high_ge_max_oc | 56.15 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2015-11-18 | high_ge_max_oc | 59.4 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2015-11-24 | high_ge_max_oc | 59 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2015-12-11 | low_le_min_oc | 58.55 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-01-15 | high_ge_max_oc | 48.4 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-03-10 | high_ge_max_oc | 40.75 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-03-11 | high_ge_max_oc | 40.75 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-03-15 | low_le_min_oc | 40.75 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-04-01 | high_ge_max_oc | 61 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-04-06 | high_ge_max_oc | 68.2 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-04-08 | high_ge_max_oc | 78 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-04-29 | low_le_min_oc | 82.5 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-03 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-04 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-05 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-06 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-09 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-10 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-11 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-12 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-13 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-16 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-17 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-18 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-19 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-20 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-23 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-24 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-26 | low_le_min_oc | 64.45 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-27 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-30 | high_ge_max_oc | 50 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-07-08 | high_ge_max_oc | 50.05 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-07-11 | high_ge_max_oc | 50.05 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-07-20 | high_ge_max_oc | 62.85 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-07-26 | low_le_min_oc | 71.65 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-01 | high_ge_max_oc | 68.15 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-02 | high_ge_max_oc | 68.15 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-03 | high_ge_max_oc | 68.15 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-18 | low_le_min_oc | 55 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-22 | low_le_min_oc | 55 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-23 | high_ge_max_oc | 65.6 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-24 | high_ge_max_oc | 65.6 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-10-27 | high_ge_max_oc | 47.05 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-01-09 | high_ge_max_oc | 63.95 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-01-12 | low_le_min_oc | 84.05 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-01-13 | low_le_min_oc | 84.05 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-03-10 | low_le_min_oc | 86.65 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-08-02 | high_ge_max_oc | 74.05 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-09-01 | high_ge_max_oc | 72.6 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2018-09-04 | high_ge_max_oc | 93.2 | source_refetch_same |
| futures/continuous/FB_main.parquet | 2018-09-05 | high_ge_max_oc | 93.2 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2006-12-06 | high_ge_max_oc | 2957 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2007-08-15 | high_ge_max_oc | 3477 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2015-09-29 | high_ge_max_oc | 2389 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2016-06-17 | low_le_min_oc | 2615 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-01-25 | low_le_min_oc | 4414 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-02-06 | high_ge_max_oc | 4458 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-02-14 | low_le_min_oc | 4514 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-02-17 | high_ge_max_oc | 4084 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-02-22 | high_ge_max_oc | 3839 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-02 | low_le_min_oc | 3920 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-09 | high_ge_max_oc | 3825 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-14 | low_le_min_oc | 3811 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-22 | high_ge_max_oc | 3750 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-24 | high_ge_max_oc | 3720 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-29 | low_le_min_oc | 3966 | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-30 | high_ge_max_oc | 3815 | source_refetch_same |
| futures/continuous/HC_main.parquet | 2021-12-30 | low_le_min_oc | 4395 | source_refetch_same |
| futures/continuous/IH_main.parquet | 2020-08-06 | low_le_min_oc | 3288.6 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-03-18 | high_ge_max_oc | 2762 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-05-28 | high_ge_max_oc | 3004 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-11-16 | low_le_min_oc | 3060 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-11-17 | low_le_min_oc | 3060 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-11-18 | low_le_min_oc | 3060 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-11-19 | low_le_min_oc | 3060 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-11-20 | low_le_min_oc | 3060 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-05-03 | high_ge_max_oc | 2774 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-04 | low_le_min_oc | 3298 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-05 | low_le_min_oc | 3298 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-06 | low_le_min_oc | 3298 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-07 | low_le_min_oc | 3298 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-08 | low_le_min_oc | 3298 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-11 | low_le_min_oc | 3298 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-13 | low_le_min_oc | 3419 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-14 | low_le_min_oc | 3419 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-15 | low_le_min_oc | 3419 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-09-12 | low_le_min_oc | 3124 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-09-13 | low_le_min_oc | 3124 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-09-14 | high_ge_max_oc | 2795 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-12-05 | low_le_min_oc | 3315 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-18 | high_ge_max_oc | 3202 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-19 | high_ge_max_oc | 3202 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-20 | high_ge_max_oc | 3202 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-23 | high_ge_max_oc | 3202 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-24 | high_ge_max_oc | 3202 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-25 | high_ge_max_oc | 3202 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-02-22 | high_ge_max_oc | 3028 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-09-26 | high_ge_max_oc | 3286 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-09-27 | high_ge_max_oc | 3286 | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-09-28 | high_ge_max_oc | 3286 | source_refetch_same |
| futures/continuous/LC_main.parquet | 2015-04-03 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-13 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-19 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-20 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-21 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-22 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-25 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-26 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-27 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-28 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-29 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-01 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-02 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-03 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-04 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-05 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-08 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-09 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-10 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-11 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-07-06 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-07-13 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-07-14 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-17 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-18 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-19 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-20 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-23 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-24 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-26 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-06-28 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-06-29 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-06-30 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-12-28 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-12-29 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-12-30 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2019-03-04 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2019-03-13 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2019-03-14 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/LC_main.parquet | 2019-03-15 | high_ge_max_oc | NA | source_unavailable |
| futures/continuous/LR_main.parquet | 2015-04-03 | low_le_min_oc | 2664 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-13 | high_ge_max_oc | 2488 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-19 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-20 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-21 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-22 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-25 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-26 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-27 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-28 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-29 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-01 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-02 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-03 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-04 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-05 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-08 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-09 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-10 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-11 | low_le_min_oc | 2800 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-07-06 | high_ge_max_oc | 2294 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-07-13 | low_le_min_oc | 2498 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-07-14 | low_le_min_oc | 2498 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-17 | high_ge_max_oc | 2700 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-18 | high_ge_max_oc | 2700 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-19 | high_ge_max_oc | 2700 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-20 | high_ge_max_oc | 2700 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-23 | high_ge_max_oc | 2700 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-24 | high_ge_max_oc | 2700 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-26 | high_ge_max_oc | 2700 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-06-28 | high_ge_max_oc | 2466 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-06-29 | high_ge_max_oc | 2466 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-06-30 | high_ge_max_oc | 2466 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-12-28 | high_ge_max_oc | 2915 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-12-29 | high_ge_max_oc | 2915 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-12-30 | high_ge_max_oc | 2915 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2019-03-04 | low_le_min_oc | 2578 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2019-03-13 | low_le_min_oc | 2594 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2019-03-14 | low_le_min_oc | 2594 | source_refetch_same |
| futures/continuous/LR_main.parquet | 2019-03-15 | high_ge_max_oc | 2594 | source_refetch_same |
| futures/continuous/L_main.parquet | 2007-07-31 | high_ge_max_oc | 12625 | source_refetch_same |
| futures/continuous/M_main.parquet | 2006-07-04 | low_le_min_oc | 2316 | source_refetch_same |
| futures/continuous/M_main.parquet | 2006-12-06 | high_ge_max_oc | 2316 | source_refetch_same |
| futures/continuous/M_main_real.parquet | 2006-07-04 | low_le_min_oc | 2316 | source_refetch_same |
| futures/continuous/M_main_real.parquet | 2006-12-06 | high_ge_max_oc | 2316 | source_refetch_same |
| futures/continuous/NI_main.parquet | 2023-08-28 | low_le_min_oc | 167230 | source_refetch_same |
| futures/continuous/PP_main.parquet | 2020-08-06 | low_le_min_oc | 7737 | source_refetch_same |
| futures/continuous/P_main.parquet | 2015-10-02 | high_ge_max_oc | 4362 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2015-05-13 | high_ge_max_oc | 2560 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2015-05-14 | high_ge_max_oc | 2560 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2015-07-07 | high_ge_max_oc | 2588 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2015-11-04 | low_le_min_oc | 2517 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-01-25 | high_ge_max_oc | 2520 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-01-26 | high_ge_max_oc | 2520 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-03-25 | high_ge_max_oc | 2508 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-03-28 | high_ge_max_oc | 2508 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-03-29 | high_ge_max_oc | 2508 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-03-30 | high_ge_max_oc | 2508 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-03-31 | high_ge_max_oc | 2508 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-04-01 | high_ge_max_oc | 2508 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-05-25 | low_le_min_oc | 3175 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-05-26 | low_le_min_oc | 3175 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-05-27 | low_le_min_oc | 3175 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-05-30 | low_le_min_oc | 3175 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-09-09 | high_ge_max_oc | 2604 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-12-13 | low_le_min_oc | 2725 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2017-02-06 | low_le_min_oc | 2729 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2017-03-03 | high_ge_max_oc | 2694 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2017-11-01 | high_ge_max_oc | 2759 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2018-11-06 | high_ge_max_oc | 2250 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2018-11-07 | high_ge_max_oc | 2250 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2018-11-08 | high_ge_max_oc | 2250 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2018-11-09 | high_ge_max_oc | 2250 | source_refetch_same |
| futures/continuous/RI_main.parquet | 2019-03-01 | low_le_min_oc | 2344 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-01-12 | high_ge_max_oc | 4461 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-03 | high_ge_max_oc | 4701 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-04 | high_ge_max_oc | 4701 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-05 | high_ge_max_oc | 4701 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-06 | high_ge_max_oc | 4709 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-09 | high_ge_max_oc | 4709 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-10 | high_ge_max_oc | 4709 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-11 | high_ge_max_oc | 4709 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-04-03 | high_ge_max_oc | 4703 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-04-10 | low_le_min_oc | 4829 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-04-13 | low_le_min_oc | 4829 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-04-14 | low_le_min_oc | 4829 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-04-15 | low_le_min_oc | 4829 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-10-22 | low_le_min_oc | 4170 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-07-05 | low_le_min_oc | 4210 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-07-06 | low_le_min_oc | 4210 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-07-13 | high_ge_max_oc | 4070 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-07-14 | high_ge_max_oc | 4070 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-07-15 | high_ge_max_oc | 4070 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-08-05 | high_ge_max_oc | 4115 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-08-08 | high_ge_max_oc | 4115 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2017-01-19 | high_ge_max_oc | 4980 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2017-05-17 | high_ge_max_oc | 4786 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2019-01-25 | high_ge_max_oc | 5330 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2019-02-26 | low_le_min_oc | 5122 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2019-02-27 | low_le_min_oc | 5122 | source_refetch_same |
| futures/continuous/RS_main.parquet | 2019-02-28 | low_le_min_oc | 5122 | source_refetch_same |
| futures/continuous/RU_main.parquet | 2006-07-04 | low_le_min_oc | 25440 | source_refetch_same |
| futures/continuous/RU_main.parquet | 2006-07-17 | high_ge_max_oc | 24895 | source_refetch_same |
| futures/continuous/RU_main.parquet | 2006-07-18 | high_ge_max_oc | 24895 | source_refetch_same |
| futures/continuous/RU_main.parquet | 2007-03-15 | high_ge_max_oc | 20660 | source_refetch_same |
| futures/continuous/RU_main.parquet | 2007-08-15 | high_ge_max_oc | 18985 | source_refetch_same |
| futures/continuous/RU_main.parquet | 2023-08-28 | low_le_min_oc | 13225 | source_refetch_same |
| futures/continuous/SAH_main.parquet | 2021-12-30 | low_le_min_oc | NA | source_unavailable |
| futures/continuous/SF_main.parquet | 2016-08-02 | high_ge_max_oc | 4320 | source_refetch_same |
| futures/continuous/SF_main.parquet | 2016-08-08 | low_le_min_oc | 4318 | source_refetch_same |
| futures/continuous/SF_main.parquet | 2016-08-09 | low_le_min_oc | 4318 | source_refetch_same |
| futures/continuous/SF_main.parquet | 2016-08-10 | low_le_min_oc | 4318 | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-01-22 | low_le_min_oc | 6160 | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-01-23 | low_le_min_oc | 6160 | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-05-29 | low_le_min_oc | 5100 | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-08-14 | low_le_min_oc | 5280 | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-08-17 | low_le_min_oc | 5280 | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-08-18 | low_le_min_oc | 5280 | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-08-25 | low_le_min_oc | 4728 | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-08-26 | low_le_min_oc | 4728 | source_refetch_same |
| futures/continuous/SM_main.parquet | 2016-05-24 | high_ge_max_oc | 4536 | source_refetch_same |
| futures/continuous/SN_main.parquet | 2015-07-16 | high_ge_max_oc | 108900 | source_refetch_same |
| futures/continuous/SN_main.parquet | 2015-07-17 | high_ge_max_oc | 108900 | source_refetch_same |
| futures/continuous/SN_main.parquet | 2015-07-20 | high_ge_max_oc | 108900 | source_refetch_same |
| futures/continuous/SN_main.parquet | 2023-08-28 | low_le_min_oc | 213050 | source_refetch_same |
| futures/continuous/SR_main.parquet | 2006-08-07 | high_ge_max_oc | 3810 | source_refetch_same |
| futures/continuous/SR_main.parquet | 2006-08-30 | high_ge_max_oc | 3286 | source_refetch_same |
| futures/continuous/SR_main.parquet | 2006-12-06 | high_ge_max_oc | 3747 | source_refetch_same |
| futures/continuous/SR_main.parquet | 2006-12-13 | high_ge_max_oc | 3758 | source_refetch_same |
| futures/continuous/SR_main.parquet | 2006-12-22 | high_ge_max_oc | 3758 | source_refetch_same |
| futures/continuous/SR_main.parquet | 2007-03-15 | high_ge_max_oc | 3890 | source_refetch_same |
| futures/continuous/SR_main.parquet | 2007-05-30 | low_le_min_oc | 3585 | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2006-08-07 | high_ge_max_oc | 3810 | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2006-08-30 | high_ge_max_oc | 3286 | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2006-12-06 | high_ge_max_oc | 3747 | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2006-12-13 | high_ge_max_oc | 3758 | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2006-12-22 | high_ge_max_oc | 3758 | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2007-03-15 | high_ge_max_oc | 3890 | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2007-05-30 | low_le_min_oc | 3585 | source_refetch_same |
| futures/continuous/TA_main.parquet | 2006-12-28 | high_ge_max_oc | 8896 | source_refetch_same |
| futures/continuous/TA_main.parquet | 2007-03-27 | high_ge_max_oc | 8366 | source_refetch_same |
| futures/continuous/TA_main.parquet | 2007-05-11 | high_ge_max_oc | 8632 | source_refetch_same |
| futures/continuous/TA_main.parquet | 2007-05-28 | low_le_min_oc | 8958 | source_refetch_same |
| futures/continuous/TA_main.parquet | 2007-07-10 | high_ge_max_oc | 8520 | source_refetch_same |
| futures/continuous/TA_main.parquet | 2008-10-07 | high_ge_max_oc | 6980 | source_refetch_same |
| futures/continuous/TF_main.parquet | 2019-04-30 | high_ge_max_oc | 98.865 | source_refetch_same |
| futures/continuous/V_main.parquet | 2011-01-03 | high_ge_low | 7885 | source_refetch_same |
| futures/continuous/V_main.parquet | 2011-01-03 | high_ge_max_oc | 7885 | source_refetch_same |
| futures/continuous/V_main.parquet | 2020-08-06 | low_le_min_oc | 6635 | source_refetch_same |
| futures/continuous/WH_main.parquet | 2015-05-18 | high_ge_max_oc | 2550 | source_refetch_same |
| futures/continuous/Y_main.parquet | 2007-05-30 | low_le_min_oc | 7530 | source_refetch_same |
| futures/continuous/Y_main.parquet | 2007-07-18 | high_ge_max_oc | 8112 | source_refetch_same |
| futures/weekly/CF_weekly.parquet | 2005-10-07 | low_le_min_oc | 14790 | source_refetch_same |
| futures/weekly/CF_weekly.parquet | 2005-10-14 | low_le_min_oc | 14790 | source_refetch_same |
| futures/weekly/L_weekly.parquet | 2007-08-03 | high_ge_max_oc | 12650 | source_refetch_same |
| futures/weekly/RU_weekly.parquet | 2006-07-21 | high_ge_max_oc | 24895 | source_refetch_same |
| futures/weekly/SM_weekly.parquet | 2015-05-29 | low_le_min_oc | 5100 | source_refetch_same |
| futures/weekly/SM_weekly.parquet | 2015-08-14 | low_le_min_oc | 5180 | source_refetch_same |
| futures/weekly/SN_weekly.parquet | 2015-07-17 | high_ge_max_oc | 108900 | source_refetch_same |
| futures/weekly/TF_weekly.parquet | 2019-05-03 | high_ge_max_oc | 98.865 | source_refetch_same |

## 6. 逐条处置清单

| 文件 | date | 规则 | 处置 | from | to | evidence |
|---|---|---|---|---|---|---|
| futures/continuous/AL_main.parquet | 2006-01-04 | low_le_min_oc | excepted | 19300 | - | source_refetch_same |
| futures/continuous/AL_main.parquet | 2006-12-06 | high_ge_max_oc | excepted | 20260 | - | source_refetch_same |
| futures/continuous/AL_main.parquet | 2006-12-22 | high_ge_max_oc | excepted | 20080 | - | source_refetch_same |
| futures/continuous/AL_main.parquet | 2007-03-27 | high_ge_max_oc | excepted | 19470 | - | source_refetch_same |
| futures/continuous/A_main.parquet | 2006-07-04 | low_le_min_oc | excepted | 3512 | - | source_refetch_same |
| futures/continuous/A_main.parquet | 2006-12-06 | high_ge_max_oc | excepted | 2957 | - | source_refetch_same |
| futures/continuous/A_main.parquet | 2007-04-10 | high_ge_max_oc | excepted | 3349 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-11-17 | high_ge_max_oc | excepted | 82 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-11-18 | high_ge_max_oc | excepted | 82 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-11-19 | high_ge_max_oc | excepted | 82 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-11-20 | high_ge_max_oc | excepted | 82 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-12-23 | low_le_min_oc | excepted | 82.55 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-12-24 | low_le_min_oc | excepted | 82.55 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-12-28 | high_ge_max_oc | excepted | 77.9 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2015-12-30 | high_ge_max_oc | excepted | 81.9 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-04-25 | high_ge_max_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-04-26 | high_ge_max_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-04-27 | low_le_min_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-04-28 | low_le_min_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-05 | low_le_min_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-06 | low_le_min_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-09 | low_le_min_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-10 | low_le_min_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-11 | low_le_min_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-12 | high_ge_max_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-05-13 | high_ge_max_oc | excepted | 76.3 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-07-14 | high_ge_max_oc | excepted | 92.95 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-07-22 | high_ge_max_oc | excepted | 90.65 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-08-05 | low_le_min_oc | excepted | 92.65 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-08-31 | high_ge_max_oc | excepted | 94.65 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2016-10-19 | low_le_min_oc | excepted | 97.1 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-01-10 | high_ge_max_oc | excepted | 103.6 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-01-18 | low_le_min_oc | excepted | 130 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-01-19 | low_le_min_oc | excepted | 130 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-01-20 | low_le_min_oc | excepted | 130 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-05-19 | high_ge_max_oc | excepted | 99.05 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2017-06-30 | low_le_min_oc | excepted | 120.15 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2018-04-03 | high_ge_max_oc | excepted | 124 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2018-04-11 | high_ge_max_oc | excepted | 124.95 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2018-08-10 | high_ge_max_oc | excepted | 146.5 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2018-10-19 | high_ge_max_oc | excepted | 96 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2019-02-12 | low_le_min_oc | excepted | 142.5 | - | source_refetch_same |
| futures/continuous/BB_main.parquet | 2019-03-13 | low_le_min_oc | excepted | 170.1 | - | source_refetch_same |
| futures/continuous/BU_main.parquet | 2023-08-28 | low_le_min_oc | excepted | 3735 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2008-03-19 | low_le_min_oc | excepted | 4851 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2011-07-22 | low_le_min_oc | excepted | 4895 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-07-15 | low_le_min_oc | excepted | 3970 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-07-28 | high_ge_max_oc | excepted | 3800 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-09-04 | low_le_min_oc | excepted | 3550 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-09-05 | high_ge_max_oc | excepted | 3550 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-09-12 | high_ge_max_oc | excepted | 3401 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-09-17 | low_le_min_oc | excepted | 3450 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2014-09-19 | low_le_min_oc | excepted | 3450 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-01-08 | high_ge_max_oc | excepted | 3316 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-09-14 | high_ge_max_oc | excepted | 2920 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-09-29 | high_ge_max_oc | excepted | 3100 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-09-30 | high_ge_max_oc | excepted | 3100 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-10-01 | high_ge_max_oc | excepted | 3100 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-11-05 | low_le_min_oc | excepted | 3164 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-12-02 | high_ge_max_oc | excepted | 3220 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-12-07 | high_ge_max_oc | excepted | 3220 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-12-08 | high_ge_max_oc | excepted | 3220 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-12-09 | high_ge_max_oc | excepted | 3220 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2015-12-31 | high_ge_max_oc | excepted | 3250 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-01-06 | high_ge_max_oc | excepted | 3156 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-01-08 | high_ge_max_oc | excepted | 3178 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-03-23 | high_ge_max_oc | excepted | 3152 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-03-25 | high_ge_max_oc | excepted | 3150 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-03-28 | high_ge_max_oc | excepted | 3150 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-03-31 | high_ge_max_oc | excepted | 3150 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-04-01 | high_ge_max_oc | excepted | 3150 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-04-11 | high_ge_max_oc | excepted | 3130 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-04-12 | high_ge_max_oc | excepted | 3130 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-05-11 | high_ge_max_oc | excepted | 3400 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-05-12 | high_ge_max_oc | excepted | 3400 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-05-13 | high_ge_max_oc | excepted | 3400 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-07-06 | low_le_min_oc | excepted | 3929 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-07-27 | high_ge_max_oc | excepted | 3869 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-09-05 | low_le_min_oc | excepted | 3742 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-09-06 | low_le_min_oc | excepted | 3742 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-10-19 | high_ge_max_oc | excepted | 3701 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-11-25 | low_le_min_oc | excepted | 3940 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-11-28 | low_le_min_oc | excepted | 3940 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-11-29 | low_le_min_oc | excepted | 3940 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-11-30 | low_le_min_oc | excepted | 3940 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-01 | low_le_min_oc | excepted | 3940 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-02 | low_le_min_oc | excepted | 3940 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-05 | low_le_min_oc | excepted | 3940 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-06 | low_le_min_oc | excepted | 3940 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-07 | high_ge_max_oc | excepted | 4086 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2016-12-14 | low_le_min_oc | excepted | 3940 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2017-01-11 | high_ge_max_oc | excepted | 3950 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2017-02-20 | high_ge_max_oc | excepted | 4000 | - | source_refetch_same |
| futures/continuous/B_main.parquet | 2017-02-21 | high_ge_max_oc | excepted | 4000 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-09-22 | low_le_min_oc | excepted | 14290 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-09-28 | low_le_min_oc | excepted | 14560 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-09-29 | low_le_min_oc | excepted | 14650 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-09-30 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-03 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-04 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-05 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-06 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-07 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-10 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-11 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-12 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-13 | low_le_min_oc | excepted | 15430 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2005-10-14 | low_le_min_oc | excepted | 15430 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-01-04 | low_le_min_oc | excepted | 15260 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-09-27 | low_le_min_oc | excepted | 13495 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-09-29 | high_ge_max_oc | excepted | 13540 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-09 | high_ge_max_oc | excepted | 13425 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-11 | high_ge_max_oc | excepted | 13335 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-12 | high_ge_max_oc | excepted | 13235 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-13 | low_le_min_oc | excepted | 13220 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-17 | low_le_min_oc | excepted | 13275 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-19 | high_ge_max_oc | excepted | 13295 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-20 | low_le_min_oc | excepted | 13270 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-24 | low_le_min_oc | excepted | 13420 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-25 | high_ge_max_oc | excepted | 13480 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-10-31 | high_ge_max_oc | excepted | 13375 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-11-03 | low_le_min_oc | excepted | 13375 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-11-07 | low_le_min_oc | excepted | 13435 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-11-08 | high_ge_max_oc | excepted | 13460 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2006-12-13 | high_ge_max_oc | excepted | 14215 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2007-03-27 | high_ge_max_oc | excepted | 13700 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2007-05-11 | high_ge_max_oc | excepted | 13165 | - | source_refetch_same |
| futures/continuous/CF_main.parquet | 2007-07-10 | high_ge_max_oc | excepted | 15140 | - | source_refetch_same |
| futures/continuous/CU_main.parquet | 2006-12-06 | high_ge_max_oc | excepted | 65070 | - | source_refetch_same |
| futures/continuous/CU_main.parquet | 2006-12-22 | high_ge_max_oc | excepted | 59250 | - | source_refetch_same |
| futures/continuous/CU_main_real.parquet | 2006-12-06 | high_ge_max_oc | excepted | 65070 | - | source_refetch_same |
| futures/continuous/CU_main_real.parquet | 2006-12-22 | high_ge_max_oc | excepted | 59250 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2015-06-26 | high_ge_max_oc | excepted | 48 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2015-09-10 | high_ge_max_oc | excepted | 56.15 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2015-11-18 | high_ge_max_oc | excepted | 59.4 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2015-11-24 | high_ge_max_oc | excepted | 59 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2015-12-11 | low_le_min_oc | excepted | 58.55 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-01-15 | high_ge_max_oc | excepted | 48.4 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-03-10 | high_ge_max_oc | excepted | 40.75 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-03-11 | high_ge_max_oc | excepted | 40.75 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-03-15 | low_le_min_oc | excepted | 40.75 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-04-01 | high_ge_max_oc | excepted | 61 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-04-06 | high_ge_max_oc | excepted | 68.2 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-04-08 | high_ge_max_oc | excepted | 78 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-04-29 | low_le_min_oc | excepted | 82.5 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-03 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-04 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-05 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-06 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-09 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-10 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-11 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-12 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-13 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-16 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-17 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-18 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-19 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-20 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-23 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-24 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-26 | low_le_min_oc | excepted | 64.45 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-27 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-05-30 | high_ge_max_oc | excepted | 50 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-07-08 | high_ge_max_oc | excepted | 50.05 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-07-11 | high_ge_max_oc | excepted | 50.05 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-07-20 | high_ge_max_oc | excepted | 62.85 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-07-26 | low_le_min_oc | excepted | 71.65 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-01 | high_ge_max_oc | excepted | 68.15 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-02 | high_ge_max_oc | excepted | 68.15 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-03 | high_ge_max_oc | excepted | 68.15 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-18 | low_le_min_oc | excepted | 55 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-22 | low_le_min_oc | excepted | 55 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-23 | high_ge_max_oc | excepted | 65.6 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-08-24 | high_ge_max_oc | excepted | 65.6 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2016-10-27 | high_ge_max_oc | excepted | 47.05 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-01-09 | high_ge_max_oc | excepted | 63.95 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-01-12 | low_le_min_oc | excepted | 84.05 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-01-13 | low_le_min_oc | excepted | 84.05 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-03-10 | low_le_min_oc | excepted | 86.65 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-08-02 | high_ge_max_oc | excepted | 74.05 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2017-09-01 | high_ge_max_oc | excepted | 72.6 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2018-09-04 | high_ge_max_oc | excepted | 93.2 | - | source_refetch_same |
| futures/continuous/FB_main.parquet | 2018-09-05 | high_ge_max_oc | excepted | 93.2 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2006-12-06 | high_ge_max_oc | excepted | 2957 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2007-08-15 | high_ge_max_oc | excepted | 3477 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2015-09-29 | high_ge_max_oc | excepted | 2389 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2016-06-17 | low_le_min_oc | excepted | 2615 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-01-25 | low_le_min_oc | excepted | 4414 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-02-06 | high_ge_max_oc | excepted | 4458 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-02-14 | low_le_min_oc | excepted | 4514 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-02-17 | high_ge_max_oc | excepted | 4084 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-02-22 | high_ge_max_oc | excepted | 3839 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-02 | low_le_min_oc | excepted | 3920 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-09 | high_ge_max_oc | excepted | 3825 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-14 | low_le_min_oc | excepted | 3811 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-22 | high_ge_max_oc | excepted | 3750 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-24 | high_ge_max_oc | excepted | 3720 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-29 | low_le_min_oc | excepted | 3966 | - | source_refetch_same |
| futures/continuous/FU_main.parquet | 2017-03-30 | high_ge_max_oc | excepted | 3815 | - | source_refetch_same |
| futures/continuous/HC_main.parquet | 2021-12-30 | low_le_min_oc | excepted | 4395 | - | source_refetch_same |
| futures/continuous/IH_main.parquet | 2020-08-06 | low_le_min_oc | excepted | 3288.6 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-03-18 | high_ge_max_oc | excepted | 2762 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-05-28 | high_ge_max_oc | excepted | 3004 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-11-16 | low_le_min_oc | excepted | 3060 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-11-17 | low_le_min_oc | excepted | 3060 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-11-18 | low_le_min_oc | excepted | 3060 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-11-19 | low_le_min_oc | excepted | 3060 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2015-11-20 | low_le_min_oc | excepted | 3060 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-05-03 | high_ge_max_oc | excepted | 2774 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-04 | low_le_min_oc | excepted | 3298 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-05 | low_le_min_oc | excepted | 3298 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-06 | low_le_min_oc | excepted | 3298 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-07 | low_le_min_oc | excepted | 3298 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-08 | low_le_min_oc | excepted | 3298 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-11 | low_le_min_oc | excepted | 3298 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-13 | low_le_min_oc | excepted | 3419 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-14 | low_le_min_oc | excepted | 3419 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-07-15 | low_le_min_oc | excepted | 3419 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-09-12 | low_le_min_oc | excepted | 3124 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-09-13 | low_le_min_oc | excepted | 3124 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-09-14 | high_ge_max_oc | excepted | 2795 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2016-12-05 | low_le_min_oc | excepted | 3315 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-18 | high_ge_max_oc | excepted | 3202 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-19 | high_ge_max_oc | excepted | 3202 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-20 | high_ge_max_oc | excepted | 3202 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-23 | high_ge_max_oc | excepted | 3202 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-24 | high_ge_max_oc | excepted | 3202 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-01-25 | high_ge_max_oc | excepted | 3202 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-02-22 | high_ge_max_oc | excepted | 3028 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-09-26 | high_ge_max_oc | excepted | 3286 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-09-27 | high_ge_max_oc | excepted | 3286 | - | source_refetch_same |
| futures/continuous/JR_main.parquet | 2017-09-28 | high_ge_max_oc | excepted | 3286 | - | source_refetch_same |
| futures/continuous/LC_main.parquet | 2015-04-03 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-13 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-19 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-20 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-21 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-22 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-25 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-26 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-27 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-28 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-05-29 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-01 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-02 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-03 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-04 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-05 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-08 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-09 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-10 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-06-11 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-07-06 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-07-13 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2015-07-14 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-17 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-18 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-19 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-20 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-23 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-24 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-05-26 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-06-28 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-06-29 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-06-30 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-12-28 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-12-29 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2016-12-30 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2019-03-04 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2019-03-13 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2019-03-14 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/LC_main.parquet | 2019-03-15 | high_ge_max_oc | excepted | - | - | source_unavailable |
| futures/continuous/LR_main.parquet | 2015-04-03 | low_le_min_oc | excepted | 2664 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-13 | high_ge_max_oc | excepted | 2488 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-19 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-20 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-21 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-22 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-25 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-26 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-27 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-28 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-05-29 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-01 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-02 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-03 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-04 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-05 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-08 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-09 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-10 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-06-11 | low_le_min_oc | excepted | 2800 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-07-06 | high_ge_max_oc | excepted | 2294 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-07-13 | low_le_min_oc | excepted | 2498 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2015-07-14 | low_le_min_oc | excepted | 2498 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-17 | high_ge_max_oc | excepted | 2700 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-18 | high_ge_max_oc | excepted | 2700 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-19 | high_ge_max_oc | excepted | 2700 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-20 | high_ge_max_oc | excepted | 2700 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-23 | high_ge_max_oc | excepted | 2700 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-24 | high_ge_max_oc | excepted | 2700 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-05-26 | high_ge_max_oc | excepted | 2700 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-06-28 | high_ge_max_oc | excepted | 2466 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-06-29 | high_ge_max_oc | excepted | 2466 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-06-30 | high_ge_max_oc | excepted | 2466 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-12-28 | high_ge_max_oc | excepted | 2915 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-12-29 | high_ge_max_oc | excepted | 2915 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2016-12-30 | high_ge_max_oc | excepted | 2915 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2019-03-04 | low_le_min_oc | excepted | 2578 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2019-03-13 | low_le_min_oc | excepted | 2594 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2019-03-14 | low_le_min_oc | excepted | 2594 | - | source_refetch_same |
| futures/continuous/LR_main.parquet | 2019-03-15 | high_ge_max_oc | excepted | 2594 | - | source_refetch_same |
| futures/continuous/L_main.parquet | 2007-07-31 | high_ge_max_oc | excepted | 12625 | - | source_refetch_same |
| futures/continuous/M_main.parquet | 2006-07-04 | low_le_min_oc | excepted | 2316 | - | source_refetch_same |
| futures/continuous/M_main.parquet | 2006-12-06 | high_ge_max_oc | excepted | 2316 | - | source_refetch_same |
| futures/continuous/M_main_real.parquet | 2006-07-04 | low_le_min_oc | excepted | 2316 | - | source_refetch_same |
| futures/continuous/M_main_real.parquet | 2006-12-06 | high_ge_max_oc | excepted | 2316 | - | source_refetch_same |
| futures/continuous/NI_main.parquet | 2023-08-28 | low_le_min_oc | excepted | 167230 | - | source_refetch_same |
| futures/continuous/PP_main.parquet | 2020-08-06 | low_le_min_oc | excepted | 7737 | - | source_refetch_same |
| futures/continuous/P_main.parquet | 2015-10-02 | high_ge_max_oc | excepted | 4362 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2015-05-13 | high_ge_max_oc | excepted | 2560 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2015-05-14 | high_ge_max_oc | excepted | 2560 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2015-07-07 | high_ge_max_oc | excepted | 2588 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2015-11-04 | low_le_min_oc | excepted | 2517 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-01-25 | high_ge_max_oc | excepted | 2520 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-01-26 | high_ge_max_oc | excepted | 2520 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-03-25 | high_ge_max_oc | excepted | 2508 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-03-28 | high_ge_max_oc | excepted | 2508 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-03-29 | high_ge_max_oc | excepted | 2508 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-03-30 | high_ge_max_oc | excepted | 2508 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-03-31 | high_ge_max_oc | excepted | 2508 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-04-01 | high_ge_max_oc | excepted | 2508 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-05-25 | low_le_min_oc | excepted | 3175 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-05-26 | low_le_min_oc | excepted | 3175 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-05-27 | low_le_min_oc | excepted | 3175 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-05-30 | low_le_min_oc | excepted | 3175 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-09-09 | high_ge_max_oc | excepted | 2604 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2016-12-13 | low_le_min_oc | excepted | 2725 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2017-02-06 | low_le_min_oc | excepted | 2729 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2017-03-03 | high_ge_max_oc | excepted | 2694 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2017-11-01 | high_ge_max_oc | excepted | 2759 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2018-11-06 | high_ge_max_oc | excepted | 2250 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2018-11-07 | high_ge_max_oc | excepted | 2250 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2018-11-08 | high_ge_max_oc | excepted | 2250 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2018-11-09 | high_ge_max_oc | excepted | 2250 | - | source_refetch_same |
| futures/continuous/RI_main.parquet | 2019-03-01 | low_le_min_oc | excepted | 2344 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-01-12 | high_ge_max_oc | excepted | 4461 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-03 | high_ge_max_oc | excepted | 4701 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-04 | high_ge_max_oc | excepted | 4701 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-05 | high_ge_max_oc | excepted | 4701 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-06 | high_ge_max_oc | excepted | 4709 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-09 | high_ge_max_oc | excepted | 4709 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-10 | high_ge_max_oc | excepted | 4709 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-03-11 | high_ge_max_oc | excepted | 4709 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-04-03 | high_ge_max_oc | excepted | 4703 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-04-10 | low_le_min_oc | excepted | 4829 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-04-13 | low_le_min_oc | excepted | 4829 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-04-14 | low_le_min_oc | excepted | 4829 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-04-15 | low_le_min_oc | excepted | 4829 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2015-10-22 | low_le_min_oc | excepted | 4170 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-07-05 | low_le_min_oc | excepted | 4210 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-07-06 | low_le_min_oc | excepted | 4210 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-07-13 | high_ge_max_oc | excepted | 4070 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-07-14 | high_ge_max_oc | excepted | 4070 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-07-15 | high_ge_max_oc | excepted | 4070 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-08-05 | high_ge_max_oc | excepted | 4115 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2016-08-08 | high_ge_max_oc | excepted | 4115 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2017-01-19 | high_ge_max_oc | excepted | 4980 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2017-05-17 | high_ge_max_oc | excepted | 4786 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2019-01-25 | high_ge_max_oc | excepted | 5330 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2019-02-26 | low_le_min_oc | excepted | 5122 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2019-02-27 | low_le_min_oc | excepted | 5122 | - | source_refetch_same |
| futures/continuous/RS_main.parquet | 2019-02-28 | low_le_min_oc | excepted | 5122 | - | source_refetch_same |
| futures/continuous/RU_main.parquet | 2006-07-04 | low_le_min_oc | excepted | 25440 | - | source_refetch_same |
| futures/continuous/RU_main.parquet | 2006-07-17 | high_ge_max_oc | excepted | 24895 | - | source_refetch_same |
| futures/continuous/RU_main.parquet | 2006-07-18 | high_ge_max_oc | excepted | 24895 | - | source_refetch_same |
| futures/continuous/RU_main.parquet | 2007-03-15 | high_ge_max_oc | excepted | 20660 | - | source_refetch_same |
| futures/continuous/RU_main.parquet | 2007-08-15 | high_ge_max_oc | excepted | 18985 | - | source_refetch_same |
| futures/continuous/RU_main.parquet | 2023-08-28 | low_le_min_oc | excepted | 13225 | - | source_refetch_same |
| futures/continuous/SAH_main.parquet | 2021-12-30 | low_le_min_oc | excepted | - | - | source_unavailable |
| futures/continuous/SF_main.parquet | 2016-08-02 | high_ge_max_oc | excepted | 4320 | - | source_refetch_same |
| futures/continuous/SF_main.parquet | 2016-08-08 | low_le_min_oc | excepted | 4318 | - | source_refetch_same |
| futures/continuous/SF_main.parquet | 2016-08-09 | low_le_min_oc | excepted | 4318 | - | source_refetch_same |
| futures/continuous/SF_main.parquet | 2016-08-10 | low_le_min_oc | excepted | 4318 | - | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-01-22 | low_le_min_oc | excepted | 6160 | - | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-01-23 | low_le_min_oc | excepted | 6160 | - | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-05-29 | low_le_min_oc | excepted | 5100 | - | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-08-14 | low_le_min_oc | excepted | 5280 | - | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-08-17 | low_le_min_oc | excepted | 5280 | - | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-08-18 | low_le_min_oc | excepted | 5280 | - | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-08-25 | low_le_min_oc | excepted | 4728 | - | source_refetch_same |
| futures/continuous/SM_main.parquet | 2015-08-26 | low_le_min_oc | excepted | 4728 | - | source_refetch_same |
| futures/continuous/SM_main.parquet | 2016-05-24 | high_ge_max_oc | excepted | 4536 | - | source_refetch_same |
| futures/continuous/SN_main.parquet | 2015-07-16 | high_ge_max_oc | excepted | 108900 | - | source_refetch_same |
| futures/continuous/SN_main.parquet | 2015-07-17 | high_ge_max_oc | excepted | 108900 | - | source_refetch_same |
| futures/continuous/SN_main.parquet | 2015-07-20 | high_ge_max_oc | excepted | 108900 | - | source_refetch_same |
| futures/continuous/SN_main.parquet | 2023-08-28 | low_le_min_oc | excepted | 213050 | - | source_refetch_same |
| futures/continuous/SR_main.parquet | 2006-08-07 | high_ge_max_oc | excepted | 3810 | - | source_refetch_same |
| futures/continuous/SR_main.parquet | 2006-08-30 | high_ge_max_oc | excepted | 3286 | - | source_refetch_same |
| futures/continuous/SR_main.parquet | 2006-12-06 | high_ge_max_oc | excepted | 3747 | - | source_refetch_same |
| futures/continuous/SR_main.parquet | 2006-12-13 | high_ge_max_oc | excepted | 3758 | - | source_refetch_same |
| futures/continuous/SR_main.parquet | 2006-12-22 | high_ge_max_oc | excepted | 3758 | - | source_refetch_same |
| futures/continuous/SR_main.parquet | 2007-03-15 | high_ge_max_oc | excepted | 3890 | - | source_refetch_same |
| futures/continuous/SR_main.parquet | 2007-05-30 | low_le_min_oc | excepted | 3585 | - | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2006-08-07 | high_ge_max_oc | excepted | 3810 | - | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2006-08-30 | high_ge_max_oc | excepted | 3286 | - | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2006-12-06 | high_ge_max_oc | excepted | 3747 | - | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2006-12-13 | high_ge_max_oc | excepted | 3758 | - | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2006-12-22 | high_ge_max_oc | excepted | 3758 | - | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2007-03-15 | high_ge_max_oc | excepted | 3890 | - | source_refetch_same |
| futures/continuous/SR_main_real.parquet | 2007-05-30 | low_le_min_oc | excepted | 3585 | - | source_refetch_same |
| futures/continuous/TA_main.parquet | 2006-12-28 | high_ge_max_oc | excepted | 8896 | - | source_refetch_same |
| futures/continuous/TA_main.parquet | 2007-03-27 | high_ge_max_oc | excepted | 8366 | - | source_refetch_same |
| futures/continuous/TA_main.parquet | 2007-05-11 | high_ge_max_oc | excepted | 8632 | - | source_refetch_same |
| futures/continuous/TA_main.parquet | 2007-05-28 | low_le_min_oc | excepted | 8958 | - | source_refetch_same |
| futures/continuous/TA_main.parquet | 2007-07-10 | high_ge_max_oc | excepted | 8520 | - | source_refetch_same |
| futures/continuous/TA_main.parquet | 2008-10-07 | high_ge_max_oc | excepted | 6980 | - | source_refetch_same |
| futures/continuous/TF_main.parquet | 2019-04-30 | high_ge_max_oc | excepted | 98.865 | - | source_refetch_same |
| futures/continuous/V_main.parquet | 2011-01-03 | high_ge_low | excepted | 7885 | - | source_refetch_same |
| futures/continuous/V_main.parquet | 2011-01-03 | high_ge_max_oc | excepted | 7885 | - | source_refetch_same |
| futures/continuous/V_main.parquet | 2020-08-06 | low_le_min_oc | excepted | 6635 | - | source_refetch_same |
| futures/continuous/WH_main.parquet | 2015-05-18 | high_ge_max_oc | excepted | 2550 | - | source_refetch_same |
| futures/continuous/Y_main.parquet | 2007-05-30 | low_le_min_oc | excepted | 7530 | - | source_refetch_same |
| futures/continuous/Y_main.parquet | 2007-07-18 | high_ge_max_oc | excepted | 8112 | - | source_refetch_same |
| futures/weekly/CF_weekly.parquet | 2005-10-07 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/weekly/CF_weekly.parquet | 2005-10-14 | low_le_min_oc | excepted | 14790 | - | source_refetch_same |
| futures/weekly/L_weekly.parquet | 2007-08-03 | high_ge_max_oc | excepted | 12650 | - | source_refetch_same |
| futures/weekly/RU_weekly.parquet | 2006-07-21 | high_ge_max_oc | excepted | 24895 | - | source_refetch_same |
| futures/weekly/SM_weekly.parquet | 2015-05-29 | low_le_min_oc | excepted | 5100 | - | source_refetch_same |
| futures/weekly/SM_weekly.parquet | 2015-08-14 | low_le_min_oc | excepted | 5180 | - | source_refetch_same |
| futures/weekly/SN_weekly.parquet | 2015-07-17 | high_ge_max_oc | excepted | 108900 | - | source_refetch_same |
| futures/weekly/TF_weekly.parquet | 2019-05-03 | high_ge_max_oc | excepted | 98.865 | - | source_refetch_same |

## 7. 边界声明与存量披露

- 只改动上述范围内的 parquet 的 settle 列与登记的违规单元格；未触碰 equity/、stock/、tests/、pipeline/、docs/、备份目录、futures/continuous_shfe_adj/。
- 未执行 git commit。
- settle 回填不改动行数与任何其他列；源 settle 为 0/NA 或源无该日期时保持 NA，不伪造。
- 存量披露（非本轮任务范围，未动数据）：① 64 个 continuous 部分覆盖文件的 settle 仅覆盖 2026-03-16 起上游切换窗口（历史行 NA）；② CFFEX 七品种 IC/IF/IH/IM/TF/TL/TS/T 各 175 行 settle=0（非有效结算价，本应视为缺失）；③ JR/LC/LR/MA/PM/RI/RM/RS/TA/WH 等另有零星 settle=0 行。若后续立项清洗，应按本轮同原则从源重拉并仅回填有效值。
- 回滚方式：整文件回退备份 `D:/My project/cta_research/_backup_extend_20261201/pre_engineering_archive_20261201`；台账与例外文件只追加，回滚数据时保留台账可追溯。
