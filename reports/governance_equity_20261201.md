# 股票系数据治理终验报告（equity/daily · equity/weekly · stock）

> 执行：数据治理子代理 C1（接任者，2026-12-01 深夜会话）
> 依据：`docs/schema_contract.md` v1.2（唯一权威）· 任务书 3 项未完成事项
> 基线：`D:/My project/cta_research/_backup_extend_20261201/pre_engineering_archive_20261201`（只读，工程化前 schema）
> 终验脚本：`scripts/final_verify_equity.py`（结论 **ALL PASS**，2026-12-01 实测）

---

## 0. 一页结论

| 审核项 | 结果 |
|---|---|
| 550 目标文件补数台账覆盖 | ✅ 549 append + 1 append_failed = 550，未覆盖 0 |
| 负价 57 文件逐文件处置 | ✅ 49 文件重建（13,559 行）+ 8 文件例外保留（3,826 行），未处置 0 |
| 全库行数 ≥ 3,956,732 | ✅ **4,029,522**（daily 3,521,294 / weekly 146,314 / stock 361,914） |
| 新增行 date 升序无重复、契约 12 列 | ✅ 1,349 文件全数通过（结构校验） |
| 终验报告含补数统计/口径证据/负价分类/失败清单 | ✅ 即本文件 |

**行数口径**：交接阈值 3,956,732 = catalog 统计时点（21:18）三目录之和。前任会话补数 +17,239 行，本会话补数 **+55,551 行**（daily +114 / weekly +5,347 / stock +50,090），合计较阈值 +72,790 行。

---

## 1. 补数收尾（任务 a）

### 1.1 缺口清点（以台账为准）
前任台账 `migration_equity_20261201.csv` 已有 842 条 append 记录（20,712 行台账）。以"550 目标文件中尚无 append 记录"清点缺口：

| 目录 | 目标数 | 无 append 记录 |
|---|---:|---:|
| equity/daily（基线停更 98：74×2026-03-13、19×2026-04-08、5×更早） | 98 | 6 |
| equity/weekly（全目录停更） | 148 | 145 |
| stock（整目录止于 2026-03-13） | 304 | 301 |
| **合计** | **550** | **452** |

（98 停更判定=基线 max(date)<2026-11-30，与 catalog 记载 74/19/5 分布完全一致。）

### 1.2 执行
- 工具：`scripts/fill_missing_equity.py`（复用前任 `scripts/update_equity.py` 的取数/口径/派生逻辑，仅新增缺口清单驱动与回退路径）；台账**只追加**，本会话新增 507 行（append_rows 457 + rebuild_from_daily 49 + append_failed 1）。
- **抽样验证（放量前）**：3 文件试跑——000016（回退路径 +114）、000012_weekly（标准路径 +38）、sh600015（标准路径 +176），重叠区 OHLC 中位差 ≤0.011、单位探测通过后放量。限速 0.7s/请求。
- 结果：daily 6/6、weekly 144/145、stock 301/301 成功；**本会话新增数据行 55,551**。

### 1.3 口径验证证据（与前任结论一致并复核）
1. **取数源**：新浪 `stock_zh_a_daily`（不复权 raw）。东财 `stock_zh_a_hist` 端点本会话复核仍 ConnectionError（与前任结论一致），故继续单一新浪源。
2. **价格一致性**：每文件写入前将新浪重叠区与存量逐列比对（open/high/low/close 中位差 ≤0.011），不通过即拒绝写盘。
3. **单位探测**：volume/amount/turnover 按重叠区中位比值取 10^k（daily volume=手×0.01、amount 元或元/100、turnover=新浪×100；stock 目录 OHLCV 外列维持存量 NA 约定）；探测失败即放弃该文件。
4. **派生列**：pct_change/change/amplitude 按 raw 收盘价推导，小数位随各文件存量（前任已以 600519 全史 6,052 行重叠验证 0 不一致，本会话抽样复核一致）。
5. **周线**：由新浪日线按契约 v1.2 聚合（周五锚、date=周内最后交易日），停更周的后半周作为新 bar 追加。
6. **写盘自检**：行数自洽、date 严格升序无重复、契约 12 列、复读复读校验（沿用前任 `finalize_and_write`）。

### 1.4 新增回退路径（本会话发现的上游缺陷）
新浪 `getAmountBySymbol`（流通股本，仅用于 turnover）对部分代码返回空（实测 sz000016/sz000961），导致 `stock_zh_a_daily` 整体抛 JSONDecodeError——**这正是前任 6 个 daily 文件失败的根因**。回退：复用同一 klc_kl.js K线端点（价格/量/额同源），turnover 置 NA 并在台账 note 标记 `turnover=NA(amount_src_missing)`。触发文件 2 个：`equity/daily/000016_daily.parquet`（+114）、`equity/weekly/000016_weekly.parquet`（+25）。

---

## 2. 负价治理（任务 b）

### 2.1 根因（实测，比交接描述更进一步）
`equity/weekly` 存量为**东财前复权（qfq）口径**；`equity/daily` 为**不复权（raw）口径**（adj_factor 恒 1.0，与新浪 raw 逐值一致）。长期高分红股票的 qfq 序列扣减分红后早期价格为负——如 000001 周线 1991-04-06 close=-2.73，而同日日线 raw=49.00。**负价是复权口径伪影，非数据丢失**；catalog 中"共 57 条明细"实为 57 个文件、**17,385 行**。

### 2.2 逐行分类（与同代码 equity/daily 同日比对）
| 类别 | 行数 | 文件数 | 处置 |
|---|---:|---:|---|
| daily 同日也 ≤0（双源一致） | **0** | 0 | （规则存在但无实例） |
| daily 同日 >0 | **13,559** | 49 | 重建 `action=rebuild_from_daily` |
| daily 同日无数据（日线文件缺失或该日无行） | **3,826** | 8 | 例外登记 `evidence=daily_date_missing`，保持原值 |
| **合计** | **17,385** | **57** | 未处置 0 |

### 2.3 重建实现（`scripts/fix_weekly_negative.py`）
- **聚合规则（契约 v1.2）**：周 bar = 窗口（上一根周 bar 日期, 本 bar 日期] 内日线：open=首日、high=max、low=min、close=末日、volume/amount/turnover=sum(min_count=1)。
- **单位**：重建前逐文件用"干净周"（close>0）探测周线/日线聚合比值：**volume 49/49 文件=×1**（聚合规则得证）；amount ×100（25 文件，元/100 口径）或 ×1（18 文件）；6 文件 amount/turnover 探测数据不足→重建行该两列置 NA（不伪造）。price 一致性检查对 qfq-vs-raw 必然不通，正是重建的动机本身，不作为门槛；volume 比值非 10^k 即放弃。
- **派生列**：重建行的 pct_change/change/amplitude 在 **raw 空间**内计算（基准=窗口前最后一个交易日日线收盘），与文件既有小数位对齐；**不回改相邻 qfq 行**（其后继行保持原值，接缝已在此声明）。
- **写盘校验**：行数不变、date 逐行不变、非目标行逐值不变、重建行 close>0 且 OHLC 无缺失、复读校验；台账 49 行 `rebuild_from_daily`（note 含 rows/span/单位/例外计数）。
- **幂等**：重跑零写入；例外登记按 (file,date,rule) 去重跳过。

### 2.4 例外台账
`reports/price_exceptions_20261201.csv` 追加 equity 行 **3,826** 条：`rule=close_nonpositive, evidence=daily_date_missing`（rule 短名与期货系一致）。终验：周线剩余负价行 3,826 = 台账 equity 行数 3,826 ✅（无遗漏、无多登）。

> **更正披露**：试跑与全量重跑曾对 000001 重复追加 38 条例外（总数一度 4,297）。已仅移除本会话引入的 38 条完全重复行（4,259 = 期货系 433 + equity 3,826），期货系原始行逐行未动；脚本已改为幂等登记。台账 file 首列为 BOM（`\ufefffile`，前任遗留），本会话所有新读取均用 utf-8-sig，未改写台账。

---

## 3. 失败清单（如实登记，未伪造）

| # | 文件/范围 | 现象 | 处置与证据 |
|---|---|---|---|
| 1 | `equity/weekly/300803_weekly.parquet` | 周线与日线聚合重叠区 open/high/low 中位差 0.08（周线为东财 qfq 快照，与库内 raw 日线及新浪均不同源，另 2026-01-30 当周量差 ×6） | **append_failed**（台账已记诊断）；止于 2026-03-11，待专项立项统一口径后处理 |
| 2 | 21 个文件 rows=0：daily 5（000961/300312/300367/600260/600387）、weekly 6（000961/300312/300367/600083/600175/600260）、stock 16（sh600837、sz300038/300064/300089/300090/300104/300108/300114/300116/300117/300156/300178/300186/300202/300208/300216） | 新浪源数据终点 == 库内 old_max（长期停牌/退市，源头无新数据） | 已实测各文件 source_end==old_max（`scripts/_rows0_source_end.json` 逐文件留证），台账 rows=0 如实登记；600083 新浪 K线端点返回空（退市） |
| 3 | `equity/daily/000016_daily.parquet`（深康佳A） | 新浪 K线止于 **2026-09-03**，之后无数据；东财端点不可用无法独立旁证 | 已补至源终点 2026-09-03（+114 行），9 月后窗口无源可取，未伪造；建议后续以其他源复核是否停牌 |
| 4 | 6 文件（000012/000034/000036/000062/002415/600000 weekly） | 1990s 日线 amount/turnover 缺失，单位不可探测 | 重建行该两列 NA（不伪造），台账 note 标注 |

---

## 4. 结构终验（终验脚本输出摘要）

```
ledger rows: 21219 (handover 基数 20712, 只增不改)
targets=550 (daily_stale=98, weekly=148, stock=304); append=549, failed=1, 未覆盖=0
equity/daily: files=897 ok=897 rows=3521294
equity/weekly: files=148 ok=148 rows=146314
stock:       files=304 ok=304 rows=361914
TOTAL rows = 4029522 (>= 3,956,732: PASS)
date 与基线不一致单元格合计: 0
equity/weekly 剩余负价行: 3826 = 例外台账 equity 行 3826: PASS
负价 57 文件处置: 重建=49, 例外保留=8, 未处置=0
===== 结论: ALL PASS =====
```

- 契约 12 列、date 升序无重复无缺失：1,349 文件全部通过。
- 基线对照（基线为工程化前 schema，按目录列映射后比对公共列）：非重建文件基线区间逐值一致；49 个重建文件基线正价行逐值一致、负价行仅"重建(close>0)或例外保留(值未动)"两种状态；date 无一差异。
- stock 目录 11 个 string dtype 文件已被前任修复为 double/int64（本会话核验，全部成功追加）。

## 5. 遗留风险与建议（不在本次授权范围，供立项）

1. **weekly(qfq) vs daily(raw) 口径分裂**：两目录不可混算收益；重建行（raw）与相邻行（qfq）存在接缝，收益计算建议统一改用 daily(raw) 自聚合并配合 adj_factor 体系。
2. `300803_weekly` 口径独立，待专项。
3. equity/daily 已知存量违规 2 条（000895.SZ 2015-08-25 负价、600690 1994-04-04 high<open）属 daily 自身问题，不在本次 550/负价 57 授权内，仍待治理（000895 负价未入例外台账，质量门仍 FAIL，保持可见）。
4. 东财端点不可用限制了独立旁证能力（000016 九月后状态、300803 口径仲裁）。

## 6. 本会话产物清单

- 脚本：`scripts/fill_missing_equity.py`、`scripts/fix_weekly_negative.py`、`scripts/final_verify_equity.py`（证据 JSON：`_missing_452.json`、`_neg_weekly.json`、`_neg_detail.json`、`_rebuild_check.json`、`_neg_fix_log.json`、`_rows0_source_end.json`）
- 台账：`reports/migration_equity_20261201.csv` 追加 507 行（20,712 → 21,219，只追加）
- 例外台账：`reports/price_exceptions_20261201.csv` 4,259 行（期货系 433 + equity 3,826）
- 数据：仅 equity/daily、equity/weekly、stock 三目录 parquet；未动 futures/、tests/、pipeline/、docs/、备份；未 git commit
