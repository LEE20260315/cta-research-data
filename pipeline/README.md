# pipeline —— 数据质量校验入口

## run_checks.py（单一入口）

对契约目录做**只读**校验（schema 契约 / date 质量 / 价格合理性 / 跨品种日历对齐），
绝不写任何 parquet。规则实现与 `tests/test_data_quality.py` 共用同一份代码
（`tests/conftest.py`），避免两处维护。

### 用法

```bash
python pipeline/run_checks.py                            # 默认校验全部 5 个契约目录
python pipeline/run_checks.py --dir futures/continuous   # 只校验指定目录（--dir 可重复）
python pipeline/run_checks.py --dir futures/weekly --dir equity/daily
python pipeline/run_checks.py --data-root <其他数据根>    # 覆盖数据根目录（默认=项目根）
```

契约目录（列序硬编码于 `tests/conftest.py` 的 `CONTRACT`，与
`docs/schema_contract.md` 一字不差）：
`futures/continuous`, `futures/weekly`, `equity/daily`, `equity/weekly`, `stock`。

### 输出

- stdout：逐目录 PASS/FAIL 统计 + 失败明细（每目录最多展开 30 条，防刷屏）
- 完整报告落盘：`reports/validation_<YYYYmmdd_HHMMSS>.txt`（utf-8；同一秒内
  连续运行时自动追加微秒后缀，避免覆盖上一份）
- 契约目录缺失或没有任何 parquet 文件也算 FAIL（与 pytest 行为一致）
- WARN 级结果（日历对齐差异 >3 天）只提示，不影响结论与退出码

### 退出码语义

| 退出码 | 含义 |
|--------|------|
| 0 | 无 FAIL（允许 WARN） |
| 1 | 存在任一 FAIL（schema / date / 价格 / 目录缺失 / 读取失败），必须修复后重跑 |
| 2 | 用法错误（未登记目录、参数错误） |

### 校验规则清单（实现在 tests/conftest.py）

1. **schema 契约**：每目录每文件列名+顺序精确等于契约；期货缺 settle、
   股票缺任一列 → FAIL。
2. **date 质量**：dtype 为 datetime64；升序（相邻相等由重复规则抓）；无重复；无 NA/NaT。
3. **价格合理性**：close>0 且非 NaN；high>=low；high>=max(open,close)；
   low<=min(open,close)；volume>=0 且非 NaN；open/high/low 含 NaN 亦 FAIL
   （OHLC 关系无法验证）。违规打印 行号(0 基)+日期+数值。
4. **日历对齐（WARN）**：futures/continuous 中实际存在的流动性品种
   （AG/AL/RB/CU/M/TA），各自最新 250 个交易日日期集合与联合交易日历
   差异 >3 天 → WARN 并打印差异样本，不判 FAIL。

## 配套测试（pytest）

```bash
pytest tests/test_data_quality.py                 # 全部契约目录
DQ_SUBDIRS=futures/continuous,futures/weekly pytest tests/test_data_quality.py  # 抽样
```

环境变量：
- `DQ_SUBDIRS`：逗号分隔，限定本次测试覆盖的契约目录（未选中的目录显式 SKIP）
- `DQ_DATA_ROOT`：覆盖数据根目录（便于对快照校验）

> 注意：其他子代理并行重写数据期间，抽样运行结果只代表抽样时刻状态；
> 全量 PASS 由审核人在数据重写完成后统一跑 `python pipeline/run_checks.py` 确认。
