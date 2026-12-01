"""
验证脚本：每个品种和股票每年随机抽取10个样本
"""
import pandas as pd
import numpy as np
import os

np.random.seed(42)

BASE = r"C:\Users\强\.openakita\workspaces\default\data\cta_research"

# 期货
futures_dir = os.path.join(BASE, "futures/continuous")
futures = sorted([f.replace('_main.parquet','') for f in os.listdir(futures_dir) if f.endswith('.parquet')])

# 股票
stock_dir = os.path.join(BASE, "equity/daily")
stocks = sorted([f.replace('_daily.parquet','') for f in os.listdir(stock_dir) if f.endswith('.parquet')])

print(f"期货: {len(futures)}个, 股票: {len(stocks)}只\n")

results = []

# === 期货验证 ===
print("=" * 80)
print("期货品种验证 (每年10个样本)")
print("=" * 80)

for symbol in futures:
    try:
        df = pd.read_parquet(os.path.join(futures_dir, f"{symbol}_main.parquet"))
        df['年份'] = pd.to_datetime(df['date']).dt.year
        
        for year, grp in df.groupby('年份'):
            if len(grp) >= 10:
                samples = grp.sample(n=10, random_state=42)
            else:
                samples = grp
            
            for _, row in samples.iterrows():
                results.append({
                    '类型': '期货',
                    '代码': symbol,
                    '年份': int(year),
                    '日期': str(row['date'])[:10],
                    '收盘价': row['close']
                })
    except Exception as e:
        print(f"Error {symbol}: {e}")

# === 股票验证 ===
print("\n" + "=" * 80)
print("股票验证 (每年10个样本)")
print("=" * 80)

for code in stocks:
    try:
        df = pd.read_parquet(os.path.join(stock_dir, f"{code}_daily.parquet"))
        df['年份'] = pd.to_datetime(df['date']).dt.year
        
        for year, grp in df.groupby('年份'):
            if len(grp) >= 10:
                samples = grp.sample(n=10, random_state=42)
            else:
                samples = grp
            
            for _, row in samples.iterrows():
                results.append({
                    '类型': '股票',
                    '代码': code,
                    '年份': int(year),
                    '日期': str(row['date'])[:10],
                    '收盘价': row['close']
                })
    except Exception as e:
        print(f"Error {code}: {e}")

# 保存结果
df_result = pd.DataFrame(results)
df_result.to_csv(os.path.join(BASE, "verification_samples.csv"), index=False, encoding='utf-8-sig')

print(f"\n总样本数: {len(df_result)}")
print(df_result.head(50))
print("\n... (更多数据已保存)")
