import akshare as ak
import pandas as pd
import numpy as np
import os
from pathlib import Path
from datetime import datetime, timedelta
import time
import warnings
warnings.filterwarnings('ignore')

def get_futures_symbols():
    """获取所有期货品种列表"""
    # 基于数据库中的品种
    futures_dir = Path('futures/continuous')
    files = [f for f in os.listdir(futures_dir) if f.endswith('_main.parquet')]
    symbols = [f.replace('_main.parquet', '') for f in files]
    
    print(f"找到 {len(symbols)} 个期货品种")
    return symbols

def download_futures_data(symbol, start_year=2005, end_year=2026):
    """下载期货真实历史数据"""
    
    # AKShare需要RB0格式
    ak_symbol = f"{symbol}0"
    
    all_data = []
    
    try:
        # 分年度下载以避免AKShare限制
        for year in range(start_year, end_year + 1):
            try:
                start_date = f"{year}0101"
                end_date = f"{year}1231"
                
                print(f"  下载 {symbol} {year}年数据...", end="")
                
                df = ak.futures_main_sina(symbol=ak_symbol, start_date=start_date, end_date=end_date)
                
                if not df.empty:
                    # 转换列名
                    df_std = df.copy()
                    
                    # 映射列名
                    column_mapping = {
                        '日期': 'date',
                        '开盘价': 'open',
                        '最高价': 'high',
                        '最低价': 'low',
                        '收盘价': 'close',
                        '成交量': 'volume',
                        '持仓量': 'open_interest'
                    }
                    
                    for chinese_col, english_col in column_mapping.items():
                        if chinese_col in df_std.columns:
                            df_std[english_col] = df_std[chinese_col]
                    
                    # 只保留标准列
                    standard_cols = ['date', 'open', 'high', 'low', 'close', 'volume', 'open_interest']
                    available_cols = [col for col in standard_cols if col in df_std.columns]
                    
                    if 'date' in df_std.columns:
                        df_std['date'] = pd.to_datetime(df_std['date'])
                        df_std = df_std[available_cols]
                        all_data.append(df_std)
                        print(f" ✅ 获取 {len(df)} 条")
                    else:
                        print(f" ❌ 无date列")
                else:
                    print(f" ⚠️ 空数据")
                
                # 避免频繁请求
                time.sleep(0.5)
                
            except Exception as e:
                print(f" ❌ 失败: {str(e)[:50]}")
                time.sleep(1)
                continue
        
        # 合并所有数据
        if all_data:
            combined_df = pd.concat(all_data, ignore_index=True)
            combined_df = combined_df.drop_duplicates('date')
            combined_df = combined_df.sort_values('date')
            
            print(f"  {symbol}: 总计 {len(combined_df)} 条数据")
            print(f"    时间范围: {combined_df['date'].min().date()} ~ {combined_df['date'].max().date()}")
            print(f"    价格范围: {combined_df['close'].min():.2f} ~ {combined_df['close'].max():.2f}")
            
            return combined_df
        else:
            print(f"  {symbol}: 无数据")
            return None
            
    except Exception as e:
        print(f"  {symbol}: 下载失败 - {str(e)[:100]}")
        return None

def verify_downloaded_data(df, symbol):
    """验证下载的数据质量"""
    if df is None or len(df) == 0:
        return False
    
    print(f"  验证 {symbol} 数据:")
    
    # 1. 检查数据量
    print(f"    数据量: {len(df)}")
    
    # 2. 检查时间连续性
    df_sorted = df.sort_values('date')
    date_diff = df_sorted['date'].diff().dt.days.dropna()
    
    if len(date_diff) > 0:
        avg_gap = date_diff.mean()
        max_gap = date_diff.max()
        print(f"    平均时间间隔: {avg_gap:.2f} 天")
        print(f"    最大时间间隔: {max_gap} 天")
        
        # 检查是否有过大间隔
        if max_gap > 30:
            print(f"    ⚠️ 发现较大时间间隔")
    
    # 3. 检查价格合理性
    close_prices = df['close'].dropna()
    if len(close_prices) > 0:
        min_price = close_prices.min()
        max_price = close_prices.max()
        
        print(f"    价格范围: {min_price:.2f} ~ {max_price:.2f}")
        
        # 根据品种判断价格是否合理
        price_checks = {
            'RB': {'min': 3000, 'max': 7000, 'desc': '螺纹钢'},
            'CU': {'min': 20000, 'max': 120000, 'desc': '铜'},
            'AG': {'min': 3000, 'max': 6000, 'desc': '白银'},
            'AU': {'min': 150, 'max': 500, 'desc': '黄金'},
            'J': {'min': 600, 'max': 4500, 'desc': '焦炭'},
            'JM': {'min': 500, 'max': 4000, 'desc': '焦煤'},
            'Y': {'min': 5000, 'max': 15000, 'desc': '豆油'},
            'M': {'min': 2000, 'max': 4500, 'desc': '豆粕'},
        }
        
        if symbol in price_checks:
            expected = price_checks[symbol]
            if expected['min'] <= min_price <= expected['max'] and expected['min'] <= max_price <= expected['max']:
                print(f"    ✅ 价格符合{expected['desc']}历史区间")
                return True
            else:
                print(f"    ⚠️ 价格可能异常，预期{expected['min']}~{expected['max']}")
                return False
        else:
            print(f"    ℹ️ 未知品种价格检查")
            return True
    
    return True

def main():
    print("=== 重新下载期货真实历史数据 ===")
    print("目标: 下载主力连续的真实价格数据（不是复权或处理过的数据）")
    
    # 获取品种列表
    symbols = get_futures_symbols()
    
    # 先测试几个关键品种
    test_symbols = ['RB', 'CU', 'AG', 'J', 'Y', 'M', 'SR']
    
    results = []
    
    for symbol in test_symbols:
        print(f"\n处理 {symbol}:")
        
        # 下载数据
        df = download_futures_data(symbol, start_year=2005, end_year=2026)
        
        if df is not None and len(df) > 0:
            # 验证数据
            is_valid = verify_downloaded_data(df, symbol)
            
            if is_valid:
                # 保存数据
                output_path = Path(f'futures/continuous/{symbol}_main_real.parquet')
                df.to_parquet(output_path, compression='snappy')
                print(f"    ✅ 已保存到: {output_path}")
                
                # 随机抽样显示
                print(f"    随机抽样10天:")
                sample_df = df.sample(min(10, len(df)), random_state=42).sort_values('date')
                for idx, row in sample_df.iterrows():
                    print(f"      {row['date'].date()}: {row['close']:.2f}")
                
                results.append({
                    'symbol': symbol,
                    'status': 'success',
                    'rows': len(df),
                    'time_range': f"{df['date'].min().date()} ~ {df['date'].max().date()}",
                    'price_range': f"{df['close'].min():.2f} ~ {df['close'].max():.2f}"
                })
            else:
                results.append({
                    'symbol': symbol,
                    'status': 'invalid',
                    'rows': len(df) if df is not None else 0
                })
        else:
            results.append({
                'symbol': symbol,
                'status': 'failed',
                'rows': 0
            })
    
    # 输出结果总结
    print("\n\n=== 下载结果总结 ===")
    print(f"{'品种':<5} {'状态':<10} {'数据量':<8} {'时间范围':<25} {'价格区间':<20}")
    print("-" * 80)
    
    for res in results:
        if res['status'] == 'success':
            print(f"{res['symbol']:<5} ✅ 成功 {res['rows']:<8} {res['time_range']:<25} {res['price_range']:<20}")
        elif res['status'] == 'invalid':
            print(f"{res['symbol']:<5} ⚠️ 数据异常 {res['rows']:<8} {'N/A':<25} {'N/A':<20}")
        else:
            print(f"{res['symbol']:<5} ❌ 失败 {res['rows']:<8} {'N/A':<25} {'N/A':<20}")
    
    # 询问是否继续下载所有品种
    print(f"\n测试完成。要下载所有 {len(symbols)} 个品种吗？")
    
    return results

if __name__ == "__main__":
    main()