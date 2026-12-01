# SHFE 口径真实复权连续序列

生成日期：2026-12-01

## 这是什么

本目录的 `*_main_adj.parquet` 是**上期所（SHFE）口径**的商品期货主力连续 + 换月复权序列，**与 `futures/continuous/` 下的新浪主力连续是两套独立数据，口径不同，不可混用**。

## 为什么另建一套

- `futures/continuous/*_main.parquet` 来自新浪主力连续（`InnerFuturesNewService.getDailyKLine`，symbol=品种+"0"），**没有每日具体合约代码列**，无法知道换月时对应哪个合约，因此**无法计算真实复权因子**。
- 新浪"主力"的切换规则未公开。实测用 SHFE 具体合约按成交量/持仓量最大重建主力链，与新浪连续在 2015 年只有 93% 的交易日价格吻合，**换月切换日错位**。直接把真实因子套到新浪序列上会导致价格错位，属数据污染。
- 因此按用户"真实数据、不伪造"的要求，另建一套 SHFE 口径序列，与新浪并存、各自标注。

## 数据来源（真实，非伪造）

- 接口：`akshare.get_futures_daily(start_date, end_date, market="SHFE")` 的底层单日函数 `get_shfe_daily(date="YYYYMMDD")`，返回上期所官方当日全市场行情。
- 字段：`date/symbol/open/high/low/close/volume/open_interest/settle/variety` 均为交易所真实值。
- 覆盖：2005-01-04 起至最新交易日。各品种起始年份不同（如 CU/AL 自 2005，RB 自 2010，AG 自 2015 前后的真实上市日）——**这是真实历史，未向前补齐、未伪造**。
- 限制：郑商所（CZCE，反爬 HTTP 412）、大商所（DCE，瑞数校验 JSONDecodeError）端点当前不可用，故本目录**仅覆盖上期所/上期能源 18 个品种**。

## 复权口径（与生产仓完全一致）

算法直接复用 `D:\ProofOps\repos\futures-fundamentals-tracker\futures_tracker\processors\roll_adjust.py`，未自造定义：

- 主力链：逐日**成交量最大**（并列看持仓量），新主力需连续 ≥ 2 个交易日（`PERSIST_DAYS=2` 防抖）——见 `roll_adjust.py:5-9,23-45`。
- 换月因子：`f = P_new_close(t) / P_old_close(t)`，只用换月当时信息（PIT 合规）；旧合约当日缺价时退回最后共同价日（`factor_basis` 标注）——见 `roll_adjust.py:64-83`。
- 后复权：`adj_back(d) = close(d) × Π_{t_j > d} f_j`（历史回放用，最新价真实）——见 `roll_adjust.py:7,113-132`。
- 前复权：`adj_fwd(d) = close(d) ÷ Π_{t_j ≤ d} f_j`（PIT 诊断用）——见 `roll_adjust.py:8,113-132`。
- 无跳空校验：换月日复权收益率应等于旧合约自身真实收益率（same_day 口径达机器精度）——见 `roll_adjust.py:136-171`。

## 文件说明

- `<品种>_main_adj.parquet`：列 `date,contract,open,high,low,close,volume,open_interest,settle,adj_back,adj_fwd,cum_back,cum_fwd,roll_flag`。
  - `contract` 是当日主力具体合约代码（SHFE 真实）。
  - `adj_back/adj_fwd` 是复权价，`cum_back/cum_fwd` 是累计因子，`roll_flag=1` 为换月日。
- `<品种>_roll_events.json`：换月事件列表 `[{date,old,new,f,factor_basis}]`。
- `MANIFEST.json`：每品种行数、起止日期、合约数、换月数、无跳空校验结果、SHA256。

## 备份与复验

- 每日原始全市场行情缓存于 `C:\Users\MR.Dong\AppData\Local\Temp\shfe_raw_cache\`（可断点续传、可复算）。
- 独立复验脚本 `C:\Users\MR.Dong\Downloads\verify_shfe_adjusted.py`（只读，不信任构建脚本 MANIFEST，逐项重算 SHA/恒等式/事件合法性）。

## 回滚

本目录为**新增**，未修改任何既有数据。如需撤销，直接删除本目录即可，不影响 `futures/continuous/` 的新浪连续。
