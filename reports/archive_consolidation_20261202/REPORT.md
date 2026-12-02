# CTA 数据目录无损合并报告（2026-12-02）

> 状态：**PASS**　·　分支：`chore/consolidate-archive-20261202`　·　起点：`main` @ `4b9eadc5177b2066e2a7ca5c3af2569b419fb0e8`
> 原则：主仓只保留当前治理版本；旧归档整体迁入被 `.gitignore` 排除的本地隔离区；**不修改、不覆盖、不压缩、不删除任何行情文件**。

## 1. 迁移前后路径

| 项目 | 路径 |
|---|---|
| 旧归档（迁移前） | `D:\My project\cta_research_archive_20261201\pre_engineering` |
| 隔离区（迁移后） | `D:\My project\cta_research\_backup_extend_20261201\pre_engineering_archive_20261201` |
| HSTS 工作仓（只读数据源，路径不变） | `D:\My project\cta_research` |
| 本次治理记录 | `D:\My project\cta_research\reports\archive_consolidation_20261202` |

操作方式：同一 D 盘内对整个目录执行一次 `os.rename(source, target)`（目录 rename，移动而非复制）。迁移前确认目标不存在、无符号链接；未对任何现有文件执行写入、覆盖或 `git add`。

## 2. 迁移前实测基线

| 范围 | 文件数 | 字节数 | 说明 |
|---|---:|---:|---|
| 主仓现存文件 | 2636 | 436879899 | 排除 `.git/**`、`**/.pytest_cache/**`、本次输出目录 |
| archive/pre_engineering | 2580 | 425730828 | 全部计入，无排除 |

逐文件字段为 `path,size,mtime_ns,sha256`，见 `pre_manifest_main.csv` 与 `pre_manifest_archive.csv`。
路径规范化（POSIX 相对路径 + Unicode casefold）后：对应路径 **2532**，大小不同 **1469**，归档独有 **48**，主仓独有 **104**，与迁移前实测基线一致。

## 3. 哈希与完整性验收（全量重算，非抽样）

| 验收项 | 结果 | 判定 |
|---|---|---|
| 归档迁移前 → 迁移后 SHA256 一致 | 2580/2580 | PASS |
| 归档缺失 / 多出文件 | 0 / 0 | PASS |
| 归档 size 或 mtime_ns 变化 | 0 | PASS |
| 归档字节数 | 2580 文件共 425730828 字节（迁移前后相同） | PASS |
| 主仓迁移前既有文件 SHA256 不变 | 2636/2636 | PASS |
| 主仓既有文件缺失 / size 或 mtime_ns 变化 | 0 / 0 | PASS |
| 迁移后主仓全量清单 | 5216 文件 = 原 2636 + 迁入 2580 | PASS |
| 迁入文件是否全部位于目标目录 | 目标外新增 0 | PASS |

任何一项 FAIL 时脚本以非零码退出且不删除空外层目录；本次全部 PASS 后才继续。

## 4. 冲突与归档独有文件处置

- **1469 个同名但内容/大小不同的文件未覆盖**：主仓路径继续保留当前治理版本（迁移前 SHA256 已逐一复核不变）；旧归档原文件完整保存在隔离区同一相对路径下，可随时比对或回滚。
- **48 个归档独有文件随整体目录迁移全部保留**，未挑拣、未删除。迁移后仍为 2580/2580 哈希一致。清单：

<details>
<summary>48 个归档独有文件</summary>

- `all_82_products_percentile_report.txt`
- `check_and_fix_time.py`
- `check_data_details.py`
- `check_db.py`
- `check_stock.py`
- `complete_82_products_summary.txt`
- `create_futures_list.py`
- `create_main_structure.py`
- `download_all.py`
- `download_chuanye.py`
- `download_main.py`
- `download_main_v2.py`
- `download_results.csv`
- `download_stocks.py`
- `download_stocks_more.py`
- `download_stocks_v2.py`
- `download_stocks_v3.py`
- `final_report.py`
- `final_verification_output.py`
- `final_verify_and_fix.py`
- `fix_all_stocks.py`
- `fix_and_verify.py`
- `fix_stock_data.py`
- `fix_stock_final.py`
- `phase1_optimization_report.txt`
- `phase2_enhancement_report.txt`
- `phase3_implementation_report.txt`
- `redownload_real_futures.py`
- `stock_fix_results.csv`
- `stock_full_verification.csv`
- `stock_summary.csv`
- `stock_verification.csv`
- `stock_verification_script.py`
- `stock_verification_script_final.py`
- `stock_verification_script_v2.py`
- `stock_verification_script_v3.py`
- `test_download.py`
- `test_rb_real.parquet`
- `test_rb_real.py`
- `test_rb_real_2015_2025.parquet`
- `verification_samples.csv`
- `verify_all.py`
- `verify_all_stocks.py`
- `verify_detail.py`
- `verify_results.txt`
- `verify_samples.py`
- `verify_stocks.py`
- `walk_forward_backtest_report.txt`

</details>

- **104 个主仓独有文件**（治理后新增/重命名）原样保留，未受迁移影响。

## 5. 只读源、空目录与 Git 隔离

- **HSTS 只读源路径不变**：`D:\My project\cta_research` 仍为数据根；本次未操作 HSTS 的其他 worktree，未修改任何现有 parquet/db，未压缩或删除旧数据。
- 只有哈希、size、mtime 验收全部 PASS 后，才对已空的 `D:\My project\cta_research_archive_20261201` 执行一次 `rmdir`（仅空目录，非递归）。当前该外层目录存在状态：**已移除（仅空目录 rmdir）**；迁移前 `pre_engineering` 路径已因 rename 不存在，数据全在隔离区。
- 隔离区匹配 `.gitignore` 的 `_backup*/`，仅作本地可恢复旧快照，不进入公共数据质量扫描，也不会被 `git add`。

## 6. 回滚方法

如需恢复到迁移前布局，在 **D 盘内**把整个目标目录移回（只做目录移动，不复制、不覆盖）：

```powershell
New-Item -ItemType Directory -Force 'D:\My project\cta_research_archive_20261201'
Move-Item 'D:\My project\cta_research\_backup_extend_20261201\pre_engineering_archive_20261201' 'D:\My project\cta_research_archive_20261201\pre_engineering'
```

等价的 Python 方式：

```python
import os
os.makedirs(r'D:\My project\cta_research_archive_20261201', exist_ok=True)
os.rename(
    r'D:\My project\cta_research\_backup_extend_20261201\pre_engineering_archive_20261201',
    r'D:\My project\cta_research_archive_20261201\pre_engineering',
)
```

回滚后可用 `pre_manifest_archive.csv` 对 2580 个文件逐项复算 SHA256 校验。主仓快照文件（含 `_backup_extend_20261201/` 内原有内容）保持原位。

## 7. 证据文件与校验器说明

| 文件 | SHA256 |
|---|---|
| `pre_manifest_main.csv` | b147e5c0efaf7e09bf50f39103bf0e9d98b6bbe162db8315945c2b48608d3e60 |
| `pre_manifest_archive.csv` | da1fb6f32a30eb17c019964d93c1e34f4a04c2325a903ab538e0f40e75b42a90 |
| `post_manifest_main.csv` | a05b451124f67442adb723c505e1e28164fedd9ec9b89ddc86f69f32b6d43cdc |
| `post_manifest_archive.csv` | da1fb6f32a30eb17c019964d93c1e34f4a04c2325a903ab538e0f40e75b42a90 |
| `verification.json` | e2a8025c6fff17a4b21692875c7af0a2c903f65818ff3cf540d79d4f92ee0eca |
| `pre_summary.json` | 1846154b2dede34705c2714464891f6cf1d55b1bf5b832cd34915e518c072637 |

- `pre_manifest_*.csv`：迁移前清单；`post_manifest_*.csv`：迁移后清单；`verification.json`：机器可读验收结论。
- 诚实披露：首次验收脚本把 CSV 中的 `mtime_ns` 当字符串比较，误报 2636 个 mtime 变化并因此以 FAIL 停止（当时未删除空外层目录、未提交）；修正为整数比较后，对迁移后主仓范围全部 5216 个文件重新实算，结果如上。该次误报未隐藏，`verification.json` 为最终 PASS 版本。

## 8. 验收结论

**PASS**：2580/2580 归档文件 SHA256 与字节数不变；主仓迁移前 2636 个既有文件 SHA256/size/mtime 全不变；1469 个冲突未覆盖；48 个归档独有文件保留；空外层目录仅在全部通过后移除；无行情文件被修改、压缩或删除。
