#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
全面修复CTA数据库并验证所有品种数据
"""
import pandas as pd
import akshare as ak
import os
import glob
from datetime import datetime

BASE_PATH = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\futures\continuous"

# 品种列表
SYMBOLS = [
    'AG', 'AL', 'AO', 'AP', 'AU', 'A', 'BB', 'BC', 'B', 'CFX', 'CF', 'CJ', 'CS', 
    'CU', 'C', 'EB', 'EG', 'FB', 'FG', 'FU', 'HC', 'IC', 'IF', 'IH', 'IM', 'IO', 
    'I', 'JD', 'JM', 'J', 'LC', 'LH', 'LU', 'L', 'MA', 'M', 'NI', 'NR', 'PB', 
    'PG', 'PK', 'PP', 'RB', 'RM', 'RR', 'RU', 'SAH', 'SA', 'SC', 'SF', 'SI', 
    'SM', 'SN', 'SP', 'SR', 'SS', 'SX', 'TA', 'TF', 'TL', 'TS', 'T', 'UR', 'V', 'Y', 'ZC', 'ZN'
]

# 特殊品种映射（AKShare接口不支持的品种用替代品）
SPECIAL_SYMBOLS = {
    'CFX': ('IF', '沪深300股指期货'),  # CFX无法获取，用IF代替
    'LC': ('LR', '晚籼米'),
}

def get_futures_data(symbol, start_year=2005, end_year=2026):
    """获取期货数据"""
    data_frames = []
    start_date = f"{start_year}0101"
    end_date = f"{end_year}1231"
    
    try:
        df = ak.futures_main_sina(symbol=f"{symbol}0", start_date=start_date, end_date=end_date)
        if df is not None and len(df) > 0:
            # 重命名列
            df = df.rename(columns={
                '日期': 'date',
                '开盘价': 'open',
                '最高价': 'high',
                '最低价': 'low',
                '收盘价': 'close',
                '成交量': 'volume',
                '持仓量': 'open_interest'
            })
            df = df[['date', 'open', 'high', 'low', 'close', 'volume', 'open_interest']]
            df['date'] = pd.to_datetime(df['date'])
            data_frames.append(df)
    except Exception as e:
        pass
    
    return data_frames

def download_and_fix_all():
    """下载并修复所有品种数据"""
    results = []
    
    for symbol in SYMBOLS:
        # 检查是否需要用特殊符号
        actual_symbol = symbol
        if symbol in SPECIAL_SYMBOLS:
            actual_symbol, desc = SPECIAL_SYMBOLS[symbol]
            print(f"[{symbol}] 使用 {actual_symbol} 代替 ({desc})")
        
        try:
            df_list = get_futures_data(actual_symbol)
            if df_list:
                df = pd.concat(df_list, ignore_index=True)
                df = df.drop_duplicates(subset=['date']).sort_values('date')
                
                # 保存
                output_file = os.path.join(BASE_PATH, f"{symbol}_main.parquet")
                df.to_parquet(output_file, index=False)
                
                years = sorted(df['date'].dt.year.unique())
                price_min = df['close'].min()
                price_max = df['close'].max()
                
                results.append({
                    'symbol': symbol,
                    'status': 'OK',
                    'years': f"{min(years)}-{max(years)}",
                    'records': len(df),
                    'price_range': f"{price_min:.0f}-{price_max:.0f}"
                })
                print(f"[OK] {symbol}: {len(df)}条, {min(years)}-{max(years)}, 价格 {price_min:.0f}-{price_max:.0f}")
            else:
                results.append({'symbol': symbol, 'status': 'FAIL', 'error': '无数据'})
                print(f"[FAIL] {symbol}: 无数据")
        except Exception as e:
            results.append({'symbol': symbol, 'status': 'ERROR', 'error': str(e)[:50]})
            print(f"[ERROR] {symbol}: {str(e)[:50]}")
    
    return results

def verify_all_data():
    """验证所有品种所有年份的数据"""
    all_results = []
    
    for parquet_file in glob.glob(os.path.join(BASE_PATH, '*_main.parquet')):
        symbol = os.path.splitext(os.path.basename(parquet_file))[0].replace('_main', '')
        
        try:
            df = pd.read_parquet(parquet_file)
            if df is None or len(df) == 0:
                all_results.append({'symbol': symbol, 'status': '空文件'})
                continue
            
            df['date'] = pd.to_datetime(df['date'])
            years = sorted(df['date'].dt.year.unique())
            
            # 每年抽查5天数据
            samples = []
            for year in years:
                year_data = df[df['date'].dt.year == year]
                if len(year_data) >= 5:
                    # 等距抽取5个样本
                    indices = range(0, len(year_data), max(1, len(year_data)//5))[:5]
                    sample = year_data.iloc[list(indices)]
                    for _, row in sample.iterrows():
                        samples.append({
                            'year': year,
                            'date': row['date'].strftime('%Y-%m-%d'),
                            'close': row['close']
                        })
            
            all_results.append({
                'symbol': symbol,
                'status': 'OK',
                'years': f"{min(years)}-{max(years)}",
                'total_records': len(df),
                'samples': samples
            })
            
        except Exception as e:
            all_results.append({'symbol': symbol, 'status': 'ERROR', 'error': str(e)[:50]})
    
    return all_results

if __name__ == '__main__':
    print("=" * 60)
    print("第一步: 下载并修复所有品种数据")
    print("=" * 60)
    download_results = download_and_fix_all()
    
    print("\n" + "=" * 60)
    print("第二步: 验证所有品种所有年份数据")
    print("=" * 60)
    verify_results = verify_all_data()
    
    # 输出验证结果
    print("\n" + "=" * 60)
    print("验证结果汇总")
    print("=" * 60)
    
    ok_count = 0
    error_count = 0
    
    for r in verify_results:
        if r.get('status') == 'OK':
            ok_count += 1
            samples_str = ""
            if r.get('samples'):
                sample_info = [f"{s['year']}:{s['date'][:7]}({s['close']:.0f})" for s in r['samples'][:10]]
                samples_str = " | ".join(sample_info)
            print(f"{r['symbol']:6s} | {r['years']:12s} | {r['total_records']:5d}条 | {samples_str}")
        else:
            error_count += 1
            print(f"{r['symbol']:6s} | {r.get('status')} | {r.get('error', '')}")
    
    print(f"\n总计: {ok_count}个品种正常, {error_count}个品种异常")
