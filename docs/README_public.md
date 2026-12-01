<div align="center"><br><br>

<img src="docs/assets/banner-xicheng.png" alt="CTA 研究數據倉" width="720"/>

<br><br>

# CTA 研究數據倉

<sub>C T A &nbsp;·&nbsp; R E S E A R C H &nbsp;·&nbsp; D A T A</sub>

<br>

<sub>― 契約化，可驗證，開放使用 ―</sub>
<sub>期貨主力連續 · A 股日週線 · 遷移臺賬全程留痕</sub>

<br>

![](https://img.shields.io/badge/license-MIT-141414?style=flat-square)
![](https://img.shields.io/badge/datasets-2500%2B_parquet-141414?style=flat-square)
![](https://img.shields.io/badge/schema_contract-v1.2-141414?style=flat-square)
![](https://img.shields.io/badge/data_through-2026--12-141414?style=flat-square)

<br>

<sub><a href="#序">序</a> &nbsp;·&nbsp; <a href="#藏">藏</a> &nbsp;·&nbsp; <a href="#法">法</a> &nbsp;·&nbsp; <a href="#門">門</a> &nbsp;·&nbsp; <a href="#問">問</a></sub>

<br><br>

<img src="docs/assets/seal-xicheng.svg" alt="西城閒人" width="56"/>

<br></div>

---

## 序 <a id="序"></a>

凡治量化者，先治數；數不潔，則信號皆妄。

本倉收 CTA 與 A 股多資產研究行情二千五百餘卷：期貨主力連續日週線、
A 股日週線、基金港股宏觀指數、交易日曆與品種映射。全庫經三輪治理——
schema 契約化、逐檔案驗證、雙源價格覆核——每一列之更名、每一行之修補，
皆錄於遷移臺賬，可回溯、可復現、可整卷回退。

數據經 akshare 採自公開來源（新浪財經、東方財富等），免費開放，
僅供研究教學，不構成投資建議。

<br>

## 藏 <a id="藏"></a>

<sub>※ 統計為治理終驗實測，非估算；最新日期隨更新推進。</sub>

| 號 | 目錄 | 內容 | 卷數 | 行數 | 最新 |
|---|---|---|---:|---:|---|
| 〇一 | `futures/continuous` | 期貨主力連續日線（8 列契約） | 84 | 244,653 | 2026-11-30 |
| 〇二 | `futures/weekly` | 期貨主力連續週線 | 36 | 23,392 | 2026-12-04 |
| 〇三 | `equity/daily` | A 股日線（12 列契約，含復權因子） | 897 | 3,521,294 | 2026-12-01 |
| 〇四 | `equity/weekly` | A 股週線 | 148 | 146,314 | 2026-12-01 |
| 〇五 | `stock` | 驗證用抽樣股票 | 304 | 361,914 | 2026-12-01 |
| 〇六 | `fund/daily` `hk/daily` `macro/index` | ETF/LOF、港股通、指數日線 | 41 | 177,650 | 2026-11-30 |
| 〇七 | `calendar` `mappings` | 交易日曆（至 2030）、期貨↔股票/ETF 映射 | 2 | 10,372 | 靜態 |

<sub>※ 完整逐目錄登記（含已知缺口與治理臺賬）見 <a href="docs/data_catalog.md">docs/data_catalog.md</a>。</sub>

<br>

## 法 <a id="法"></a>

契約在先，數據在後：一切檔案必守 [docs/schema_contract.md](docs/schema_contract.md)（v1.2）。

**期貨 8 列**：

```
date, open, high, low, close, volume, open_interest, settle
```

**股票 12 列**：

```
date, open, high, low, close, volume, amount, turnover,
pct_change, change, amplitude, adj_factor
```

五行即用：

```python
import pandas as pd

rb = pd.read_parquet("futures/continuous/RB_main.parquet").set_index("date")
py = pd.read_parquet("equity/daily/000001_daily.parquet").set_index("date")
ret = py["pct_change"] / 100          # 漲跌幅單位 %
oi = rb["open_interest"]              # 持倉量（含 2026-03 上游故障窗修復）
```

<sub>※ 檔名即標的 ID（`RB_main.parquet`、`000001_daily.parquet`），檔內不設冗餘代碼列。</sub>

<br>

## 門 <a id="門"></a>

每次數據變更，必過質量之門：

```bash
python pipeline/run_checks.py                              # 全部契約目錄
python pipeline/run_checks.py --dir futures/continuous     # 抽查單目錄
pytest tests/test_data_quality.py                          # 同規則之 pytest 門禁
```

四重規則：schema 契約逐列核 · date 主鍵升序無重 · 價格合理性逐行驗 ·
跨品種日曆對齊（WARN）。退出碼：`0` 無 FAIL｜`1` 有 FAIL 必修｜`2` 用法誤。

<sub>※ 經獨立源覆核仍無法消除的歷史存量瑕疵，錄於 `reports/price_exceptions_*.csv`
例外臺賬（帶證據），質量門標記 EXCEPTED——明細仍印，退出碼不計 FAIL。誠實優先：
部分命中者仍判 FAIL，不許矇混過關。</sub>

治理三輪之痕跡，皆在 `reports/`：

| 卷 | 內容 |
|---|---|
| `migration_futures_20261201.csv` | 期貨遷移臺賬：schema 統一 + 持倉量 1,731 行真值修復 + settle 回填 |
| `migration_equity_20261201.csv` | 股票遷移臺賬：1,349 卷 12 列統一 + 停更補數 |
| `price_exceptions_20261201.csv` | 價格例外臺賬：雙源覆核後如實登記 |
| `validation_*.txt` | 質量門校驗報告（自動落盤） |

<br>

## 問 <a id="問"></a>

<details>
<summary>數據從何而來？是否即時？</summary>
<br>經 akshare 採自公開來源（新浪財富、東方財富等），日频收盤後手工更新，非即時行情。來源服務條款優先於本倉許可證。
</details>

<details>
<summary>復權口徑如何？</summary>
<br>A 股日線含 `adj_factor` 復權因子列，價格為不改寫的採集原值；期貨連續合約為主力拼接，拼接日或有跳空，回測時請自行處理換月。
</details>

<details>
<summary>為何有「例外臺賬」而非全部修復？</summary>
<br>1990 年代 A 股負價、期貨早期 OHLC 瑕疵等，經獨立源重拉覆核後與存量相等——屬源頭歷史缺陷，改寫即偽造。如實登記、帶證據、可追溯，勝於靜默塗改。
</details>

<details>
<summary>持倉量為何有「真值修復」一說？</summary>
<br>2026-03-16 前後上游數據源切換，英文列短期故障丟真值，而同源 `hold` 列完好。契約 v1.1 規則 5a：一方為零/缺失、另一方為正，取正者——1,731 行真值由此保全，修復行錄於臺賬。
</details>

<details>
<summary>可以商用嗎？</summary>
<br>代碼與結構依 MIT 開放；數據本身僅限研究教學，各來源條款優先。不作投資建議，盈虧自負。
</details>

<br>

---

<div align="center">

<img src="docs/assets/seal-xicheng.svg" alt="西城閒人" width="48"/>

<br>

<sub>紙承墨，墨載意，意馭器</sub>
<br><sub>西城閒人 · 識</sub>
<br><sub>MIT © 2026 ・ LEE20260315</sub>

</div>
