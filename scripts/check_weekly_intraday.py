#!/usr/bin/env python3
"""检查周K和2小时K线数据"""

import pandas as pd
import os

BASE_PATH = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\futures"

def check_weekly():
    """检查周K数据"""
    weekly_path = os.path.join(BASE_PATH, "weekly")
    files = [f for f in os.listdir(weekly_path) if f.endswith('.parquet')]
    
    print("=" * 80)
    print("周K数据检查结果")
    print("=" * 80)
    
    results = []
    for f in sorted(files):
        symbol = f.replace('_weekly.parquet', '')
        df = pd.read_parquet(os.path.join(weekly_path, f))
        
        close_prices = df['close'].dropna()
        has_negative = (close_prices < 0).any()
        has_zero = (close_prices == 0).any()
        price_min = close_prices.min()
        price_max = close_prices.max()
        count = len(df)
        
        status = "❌ 异常" if has_negative or has_zero else "✅ 正常"
        
        results.append({
            'symbol': symbol,
            'count': count,
            'min': price_min,
            'max': price_max,
            'negative': has_negative,
            'zero': has_zero,
            'status': status
        })
    
    df_result = pd.DataFrame(results)
    print(df_result.to_string(index=False))
    
    abnormal = df_result[(df_result['negative']) | (df_result['zero'])]
    print(f"\n异常品种数: {len(abnormal)}")
    
    return df_result

def check_intraday():
    """检查2小时K线数据"""
    intraday_path = os.path.join(BASE_PATH, "intraday")
    
    print("\n" + "=" * 80)
    print("2小时K线数据检查结果")
    print("=" * 80)
    
    if not os.path.exists(intraday_path):
        print("intraday目录不存在")
        return None
    
    files = [f for f in os.listdir(intraday_path) if f.endswith('.parquet')]
    
    if not files:
        print("intraday目录为空，需要下载2小时K线数据")
        return None
    
    results = []
    for f in sorted(files):
        symbol = f.replace('_2h.parquet', '')
        df = pd.read_parquet(os.path.join(intraday_path, f))
        
        close_prices = df['close'].dropna()
        has_negative = (close_prices < 0).any()
        price_min = close_prices.min()
        price_max = close_prices.max()
        count = len(df)
        
        status = "❌ 异常" if has_negative else "✅ 正常"
        
        results.append({
            'symbol': symbol,
            'count': count,
            'min': price_min,
            'max': price_max,
            'negative': has_negative,
            'status': status
        })
    
    df_result = pd.DataFrame(results)
    print(df_result.to_string(index=False))
    
    return df_result

if __name__ == "__main__":
    weekly_result = check_weekly()
    intraday_result = check_intraday()
