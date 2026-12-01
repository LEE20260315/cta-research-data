"""
从腾讯/新浪API下载股票真实日K数据
"""
import os
import pandas as pd
import requests
from datetime import datetime
import time
import json

# 常用A股
STOCKS = [
    ("sh600519", "茅台"),
    ("sz000001", "平安银行"),
    ("sh600036", "招商银行"),
    ("sz000858", "五粮液"),
    ("sz300750", "宁德时代"),
    ("sz002594", "比亚迪"),
    ("sz000661", "长春高新"),
    ("sh600900", "长江电力"),
    ("sh601318", "中国平安"),
    ("sz000333", "美的集团"),
    ("sz000651", "格力电器"),
    ("sh600276", "恒瑞医药"),
    ("sh601888", "中国中免"),
    ("sz002475", "立讯精密"),
    ("sh600030", "中信证券"),
    ("sh601012", "隆基绿能"),
    ("sz000725", "京东方A"),
    ("sh601166", "兴业银行"),
    ("sh600016", "民生银行"),
    ("sh600000", "浦发银行"),
    ("sh601398", "工商银行"),
    ("sh601939", "建设银行"),
    ("sh601288", "农业银行"),
    ("sh601988", "中国银行"),
    ("sh601328", "交通银行"),
    ("sz000002", "万科A"),
    ("sh600048", "保利发展"),
    ("sh600050", "中国联通"),
    ("sh600028", "中国石化"),
    ("sh601857", "中国石油"),
]

OUTPUT_DIR = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\stock"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def download_from_sina(symbol, name):
    """从新浪API下载股票数据"""
    try:
        # 新浪历史数据API (日K)
        url = f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol={symbol}&scale=240&ma=no&datalen=1024"
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://finance.sina.com.cn/'
        }
        
        response = requests.get(url, headers=headers, timeout=10)
        
        if response.status_code != 200:
            return False, f"HTTP {response.status_code}"
        
        text = response.text
        if not text or text == 'null' or text == '[]':
            return False, "无数据"
        
        # 解析JSON
        data = json.loads(text)
        if not data:
            return False, "空数据"
        
        # 转换为DataFrame
        df = pd.DataFrame(data)
        
        # 转换数据类型 (字符串转数字)
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # 重命名列
        df = df[['day', 'open', 'high', 'low', 'close', 'volume']]
        df.columns = ['Date', 'Open', 'High', 'Low', 'Close', 'Volume']
        
        # 删除无效行
        df = df.dropna()
        
        if len(df) < 10:
            return False, f"数据太少: {len(df)}"
        
        # 保存
        filename = f"{symbol}.parquet"
        filepath = os.path.join(OUTPUT_DIR, filename)
        df.to_parquet(filepath, index=False)
        
        close_min = float(df['Close'].min())
        close_max = float(df['Close'].max())
        print(f"  ✅ {symbol} ({name}): {len(df)}条, 区间 {close_min:.2f}~{close_max:.2f}")
        return True, len(df)
        
    except Exception as e:
        error_msg = str(e)[:50]
        print(f"  ❌ {symbol} ({name}): {error_msg}")
        return False, error_msg

# 下载
print("=" * 60)
print("从新浪API下载股票真实数据...")
print("=" * 60)

results = []
success_count = 0

for i, (symbol, name) in enumerate(STOCKS):
    print(f"[{i+1}/{len(STOCKS)}]", end=" ")
    success, info = download_from_sina(symbol, name)
    results.append((symbol, name, success, info))
    if success:
        success_count += 1
    time.sleep(0.2)

print("\n" + "=" * 60)
print(f"下载完成: 成功 {success_count}/{len(STOCKS)}")
print("=" * 60)

# 保存结果
result_df = pd.DataFrame(results, columns=['代码', '名称', '状态', '数据量'])
result_df.to_csv(r"C:\Users\强\.openakita\workspaces\default\data\cta_research\download_results.csv", index=False, encoding='utf-8-sig')
