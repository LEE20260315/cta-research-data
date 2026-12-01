import akshare as ak
import pandas as pd
import numpy as np
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

print("=== 测试下载RB真实数据 ===")

# 测试下载RB 2022年数据
try:
    df_2022 = ak.futures_main_sina(symbol="RB0", start_date="20220101", end_date="20221231")
    print(f"RB 2022年真实数据:")
    print(f"  数据量: {len(df_2022)}")
    print(f"  列名: {df_2022.columns.tolist()}")
    print(f"  前5行:")
    print(df_2022.head())
    
    # 价格范围
    if '收盘价' in df_2022.columns:
        print(f"  2022年价格范围: {df_2022['收盘价'].min():.2f} ~ {df_2022['收盘价'].max():.2f}")
        
        # 抽样显示
        print(f"\n  2022年抽样数据:")
        for i in range(min(10, len(df_2022))):
            print(f"    {df_2022.iloc[i]['日期']}: {df_2022.iloc[i]['收盘价']:.2f}")
    
    # 下载更多年份测试
    print(f"\n尝试下载2015-2025年数据...")
    
    all_data = []
    for year in range(2015, 2026):
        try:
            start_date = f"{year}0101"
            end_date = f"{year}1231"
            
            df_year = ak.futures_main_sina(symbol="RB0", start_date=start_date, end_date=end_date)
            
            if not df_year.empty:
                # 转换为标准格式
                df_std = df_year.copy()
                
                # 映射列名
                if '日期' in df_std.columns:
                    df_std['date'] = pd.to_datetime(df_std['日期'])
                if '收盘价' in df_std.columns:
                    df_std['close'] = df_std['收盘价']
                if '开盘价' in df_std.columns:
                    df_std['open'] = df_std['开盘价']
                if '最高价' in df_std.columns:
                    df_std['high'] = df_std['最高价']
                if '最低价' in df_std.columns:
                    df_std['low'] = df_std['最低价']
                if '成交量' in df_std.columns:
                    df_std['volume'] = df_std['成交量']
                
                # 保留需要的列
                keep_cols = ['date', 'open', 'high', 'low', 'close', 'volume']
                df_std = df_std[[col for col in keep_cols if col in df_std.columns]]
                
                all_data.append(df_std)
                print(f"  {year}: ✅ {len(df_year)} 条")
            else:
                print(f"  {year}: ⚠️ 空数据")
                
        except Exception as e:
            print(f"  {year}: ❌ {str(e)[:50]}")
    
    # 合并所有数据
    if all_data:
        combined_df = pd.concat(all_data, ignore_index=True)
        combined_df = combined_df.drop_duplicates('date')
        combined_df = combined_df.sort_values('date')
        
        print(f"\n合并结果:")
        print(f"  总数据量: {len(combined_df)}")
        print(f"  时间范围: {combined_df['date'].min().date()} ~ {combined_df['date'].max().date()}")
        print(f"  价格范围: {combined_df['close'].min():.2f} ~ {combined_df['close'].max():.2f}")
        
        # 与现有数据对比
        print(f"\n与现有数据对比:")
        try:
            existing_df = pd.read_parquet('futures/continuous/RB_main.parquet')
            
            # 找到相同时间段
            common_dates = set(existing_df['date'].dt.date).intersection(set(combined_df['date'].dt.date))
            
            if common_dates:
                # 抽样对比几个日期
                sample_dates = sorted(common_dates)[:5]
                print(f"  共同日期抽样对比:")
                
                for date in sample_dates:
                    existing_price = existing_df[existing_df['date'].dt.date == date]['close'].iloc[0]
                    real_price = combined_df[combined_df['date'].dt.date == date]['close'].iloc[0]
                    
                    diff_pct = abs((real_price - existing_price) / real_price * 100)
                    print(f"    {date}: 现有 {existing_price:.2f} vs 真实 {real_price:.2f} (差异 {diff_pct:.2f}%)")
                    
                    if diff_pct > 1:
                        print(f"      ⚠️ 价格差异较大，现有数据可能是复权数据")
            else:
                print(f"  无共同日期数据")
                
        except Exception as e:
            print(f"  读取现有数据失败: {e}")
        
        # 保存测试数据
        test_path = 'test_rb_real_2015_2025.parquet'
        combined_df.to_parquet(test_path)
        print(f"\n测试数据已保存到: {test_path}")
        
except Exception as e:
    print(f"测试失败: {e}")
    import traceback
    traceback.print_exc()