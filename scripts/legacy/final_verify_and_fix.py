import akshare as ak
import pandas as pd
import numpy as np
import os
from pathlib import Path
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

def determine_data_type(symbol, df):
    """判断数据类型：主力连续、加权、指数或其他"""
    
    if len(df) == 0:
        return "无数据"
    
    close_prices = df['close'].dropna()
    min_price = close_prices.min()
    max_price = close_prices.max()
    
    # 已知的历史真实价格区间
    real_price_ranges = {
        'RB': {'min': 3000, 'max': 7000, 'desc': '螺纹钢主力合约价格区间'},
        'CU': {'min': 20000, 'max': 120000, 'desc': '铜期货主力合约价格区间'},
        'AG': {'min': 3000, 'max': 6000, 'desc': '白银期货价格区间'},
        'AU': {'min': 150, 'max': 500, 'desc': '黄金期货价格区间'},
        'J': {'min': 600, 'max': 4500, 'desc': '焦炭期货价格区间'},
        'JM': {'min': 500, 'max': 4000, 'desc': '焦煤期货价格区间'},
        'Y': {'min': 5000, 'max': 15000, 'desc': '豆油期货价格区间'},
        'M': {'min': 2000, 'max': 4500, 'desc': '豆粕期货价格区间'},
        'SR': {'min': 2800, 'max': 8000, 'desc': '白糖期货价格区间'},
        'CF': {'min': 10000, 'max': 35000, 'desc': '棉花期货价格区间'},
        'NI': {'min': 60000, 'max': 500000, 'desc': '镍期货价格区间'},
        'SN': {'min': 90000, 'max': 500000, 'desc': '锡期货价格区间'},
        'ZN': {'min': 8000, 'max': 35000, 'desc': '锌期货价格区间'},
        'AL': {'min': 10000, 'max': 26000, 'desc': '铝期货价格区间'},
        'PB': {'min': 11000, 'max': 22000, 'desc': '铅期货价格区间'},
        'RU': {'min': 8000, 'max': 45000, 'desc': '橡胶期货价格区间'},
        'FU': {'min': 1000, 'max': 6000, 'desc': '燃料油价格区间'},
        'HC': {'min': 1500, 'max': 7000, 'desc': '热卷价格区间'},
        'L': {'min': 5000, 'max': 17000, 'desc': '塑料价格区间'},
        'PP': {'min': 5000, 'max': 12000, 'desc': '聚丙烯价格区间'},
        'V': {'min': 4000, 'max': 14000, 'desc': 'PVC价格区间'},
        'MA': {'min': 1500, 'max': 4500, 'desc': '甲醇价格区间'},
        'TA': {'min': 3000, 'max': 13000, 'desc': 'PTA价格区间'},
        'ZC': {'min': 200, 'max': 2000, 'desc': '动力煤价格区间'},
        'SC': {'min': 200, 'max': 850, 'desc': '原油价格区间'},
        'SA': {'min': 1000, 'max': 4000, 'desc': '纯碱价格区间'},
        'SF': {'min': 3000, 'max': 18000, 'desc': '硅铁价格区间'},
        'SM': {'min': 3500, 'max': 13000, 'desc': '锰硅价格区间'},
    }
    
    if symbol in real_price_ranges:
        expected_min = real_price_ranges[symbol]['min']
        expected_max = real_price_ranges[symbol]['max']
        desc = real_price_ranges[symbol]['desc']
        
        # 检查价格是否在合理范围内
        if expected_min <= min_price <= expected_max and expected_min <= max_price <= expected_max:
            return f"✅ 主力连续（{desc}）"
        elif min_price < expected_min or max_price < expected_min:
            return f"⚠️ 价格偏低，可能是复权数据"
        elif min_price > expected_max or max_price > expected_max:
            return f"⚠️ 价格偏高，可能是其他类型"
        else:
            return f"❓ 价格区间异常 {min_price:.2f}~{max_price:.2f}"
    else:
        return f"❓ 未知品种，价格 {min_price:.2f}~{max_price:.2f}"

def verify_all_futures_data():
    """验证所有期货品种的数据"""
    print("=== 验证所有期货品种数据 ===")
    
    futures_dir = Path('futures/continuous')
    files = [f for f in os.listdir(futures_dir) if f.endswith('_main.parquet')]
    
    results = []
    
    for file in files:
        symbol = file.replace('_main.parquet', '')
        
        try:
            df = pd.read_parquet(futures_dir / file)
            
            # 判断数据类型
            data_type = determine_data_type(symbol, df)
            
            # 随机抽样10天（每年至少1天）
            years = sorted(df['date'].dt.year.unique())
            samples = []
            
            for year in years:
                year_data = df[df['date'].dt.year == year]
                if len(year_data) > 0:
                    sample = year_data.sample(1, random_state=42)
                    samples.append(sample)
            
            if samples:
                sample_df = pd.concat(samples).head(10).sort_values('date')
                
                sample_list = []
                for idx, row in sample_df.iterrows():
                    sample_list.append({
                        'date': row['date'].strftime('%Y-%m-%d'),
                        'price': f"{row['close']:.2f}"
                    })
            else:
                sample_list = []
            
            results.append({
                'symbol': symbol,
                'data_type': data_type,
                'rows': len(df),
                'time_range': f"{df['date'].min().date()} ~ {df['date'].max().date()}",
                'price_range': f"{df['close'].min():.2f} ~ {df['close'].max():.2f}",
                'samples': sample_list
            })
            
        except Exception as e:
            results.append({
                'symbol': symbol,
                'error': str(e),
                'data_type': '读取失败'
            })
    
    # 输出结果
    print(f"{'品种':<5} {'数据类型':<35} {'数据量':<8} {'时间范围':<25} {'价格区间':<20}")
    print("-" * 110)
    
    all_good = True
    for res in results:
        if 'error' in res:
            print(f"{res['symbol']:<5} ❌ {res['error'][:30]:<33} {'N/A':<8} {'N/A':<25} {'N/A':<20}")
            all_good = False
        else:
            print(f"{res['symbol']:<5} {res['data_type']:<35} {res['rows']:<8} {res['time_range']:<25} {res['price_range']:<20}")
            
            # 如果有问题，标记
            if '⚠️' in res['data_type'] or '❓' in res['data_type']:
                all_good = False
    
    # 输出抽样数据
    print("\n\n=== 详细抽样数据（每个品种每年1天，最多10天）===")
    for res in results:
        if 'samples' in res and res['samples']:
            print(f"\n{res['symbol']}:")
            for i, sample in enumerate(res['samples'], 1):
                print(f"  {i}. {sample['date']}: {sample['price']}")
    
    return results, all_good

def download_real_data_for_comparison():
    """下载真实数据进行比较"""
    print("\n=== 下载真实数据进行比较 ===")
    
    # 测试几个关键品种
    test_symbols = ['RB', 'CU', 'AG', 'J', 'Y', 'M', 'SR']
    
    for symbol in test_symbols:
        try:
            # 获取2022年真实数据
            df_real = ak.futures_main_sina(symbol=f"{symbol}0", start_date="20220101", end_date="20221231")
            
            if len(df_real) > 0:
                close_col = '收盘价'
                real_min = df_real[close_col].min()
                real_max = df_real[close_col].max()
                
                print(f"{symbol} 2022年真实数据: {real_min:.2f} ~ {real_max:.2f} ({len(df_real)}天)")
                
                # 读取现有数据中的2022年
                existing_path = Path(f'futures/continuous/{symbol}_main.parquet')
                if existing_path.exists():
                    df_existing = pd.read_parquet(existing_path)
                    df_2022 = df_existing[
                        (df_existing['date'] >= pd.Timestamp('2022-01-01')) & 
                        (df_existing['date'] <= pd.Timestamp('2022-12-31'))
                    ]
                    
                    if len(df_2022) > 0:
                        existing_min = df_2022['close'].min()
                        existing_max = df_2022['close'].max()
                        
                        # 比较价格差异
                        price_diff_pct = abs((existing_min - real_min) / real_min * 100)
                        
                        if price_diff_pct < 1:  # 差异小于1%
                            print(f"  ✅ 价格匹配良好（差异 {price_diff_pct:.2f}%）")
                        else:
                            print(f"  ⚠️ 价格差异较大（差异 {price_diff_pct:.2f}%）")
                    else:
                        print(f"  ❌ 现有数据中没有2022年数据")
            else:
                print(f"{symbol}: 无法获取真实数据")
                
        except Exception as e:
            print(f"{symbol}: 测试失败 - {str(e)[:50]}")

def fix_time_format_if_needed():
    """如果需要，修复时间格式"""
    print("\n=== 检查并修复时间格式 ===")
    
    # 检查RB数据的时间格式
    rb_path = Path('futures/continuous/RB_main.parquet')
    
    if not rb_path.exists():
        print("RB数据文件不存在")
        return False
    
    df = pd.read_parquet(rb_path)
    
    # 检查时间列
    if 'date' in df.columns:
        date_dtype = df['date'].dtype
        print(f"时间列类型: {date_dtype}")
        
        if isinstance(date_dtype, pd.core.dtypes.dtypes.DatetimeTZDtype) or date_dtype == 'datetime64[ns]':
            print("✅ 时间格式已经是正确的datetime格式")
            
            # 检查是否有异常的时间值
            date_series = pd.to_datetime(df['date'], errors='coerce')
            invalid_dates = date_series.isna().sum()
            
            if invalid_dates > 0:
                print(f"⚠️ 发现 {invalid_dates} 个无效时间值")
                return True  # 需要修复
            else:
                print("✅ 所有时间值都有效")
                return False  # 不需要修复
        else:
            print(f"⚠️ 时间格式异常: {date_dtype}")
            return True  # 需要修复
    else:
        print("❌ 没有找到date列")
        return True  # 需要修复

def redownload_problematic_data():
    """重新下载有问题的数据"""
    print("\n=== 重新下载有问题的数据 ===")
    
    # 这里列出需要重新下载的品种
    problematic_symbols = []  # 从验证结果中判断哪些需要重新下载
    
    # 先验证，再决定哪些需要重新下载
    verification_results, all_good = verify_all_futures_data()
    
    if all_good:
        print("\n✅ 所有数据看起来都正常，无需重新下载")
        return True
    
    print("\n⚠️ 发现有问题数据，准备重新下载...")
    
    # 找出有问题的品种
    for res in verification_results:
        if 'error' not in res and ('⚠️' in res['data_type'] or '❓' in res['data_type']):
            problematic_symbols.append(res['symbol'])
    
    print(f"需要重新下载的品种: {problematic_symbols}")
    
    # 实际重新下载逻辑
    # 这里需要实现具体的重新下载代码
    return False

def main():
    print("开始最终验证和修复期货数据...")
    
    # 1. 验证所有数据
    verification_results, all_good = verify_all_futures_data()
    
    # 2. 检查时间格式
    need_fix_time = fix_time_format_if_needed()
    
    # 3. 下载真实数据比较
    download_real_data_for_comparison()
    
    # 4. 如果需要，重新下载有问题数据
    if not all_good or need_fix_time:
        print("\n⚠️ 发现问题，需要修复...")
        redownload_problematic_data()
    else:
        print("\n✅ 所有数据验证通过！")
    
    print("\n验证完成！")

if __name__ == "__main__":
    main()