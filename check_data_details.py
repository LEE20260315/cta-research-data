import akshare as ak
import pandas as pd
import numpy as np
import os
from pathlib import Path
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

def test_akshare_api():
    """测试AKShare API获取真实数据"""
    print("=== 测试AKShare API ===")
    
    # 测试RB数据
    try:
        df_rb = ak.futures_main_sina(symbol="RB0", start_date="20220101", end_date="20221231")
        print("AKShare返回RB数据:")
        print(f"形状: {df_rb.shape}")
        print(f"列名: {df_rb.columns.tolist()}")
        print(f"前5行:")
        print(df_rb.head())
        print(f"后5行:")
        print(df_rb.tail())
        
        # 检查列名映射
        print(f"\n列名分析:")
        for col in df_rb.columns:
            print(f"  '{col}': {df_rb[col].dtype}, 示例: {df_rb[col].iloc[0] if len(df_rb) > 0 else 'N/A'}")
        
    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()

def check_existing_futures_data():
    """检查现有期货数据的细节"""
    print("\n=== 检查现有期货数据细节 ===")
    
    # 检查几个关键品种
    symbols = ['RB', 'CU', 'AG', 'J', 'Y']
    
    for symbol in symbols:
        file_path = Path(f'futures/continuous/{symbol}_main.parquet')
        
        if not file_path.exists():
            print(f"{symbol}: 文件不存在")
            continue
        
        try:
            df = pd.read_parquet(file_path)
            print(f"\n{symbol}数据:")
            print(f"  数据量: {len(df)}")
            print(f"  时间范围: {df['date'].min()} ~ {df['date'].max()}")
            print(f"  价格范围: {df['close'].min():.2f} ~ {df['close'].max():.2f}")
            
            # 随机抽样10天
            np.random.seed(42)
            sample_size = min(10, len(df))
            sample_indices = np.random.choice(len(df), sample_size, replace=False)
            
            sample_df = df.iloc[sample_indices].copy()
            sample_df = sample_df.sort_values('date')
            
            print(f"  随机抽样10天数据:")
            for idx, row in sample_df.iterrows():
                date_str = row['date'].strftime('%Y-%m-%d')
                print(f"    {date_str}: {row['close']:.2f}")
            
            # 判断数据类型
            if symbol == 'RB':
                if 3000 < df['close'].min() < 5000 and 4000 < df['close'].max() < 7000:
                    print(f"  数据类型: ✅ 主力连续（符合螺纹钢历史价格区间）")
                else:
                    print(f"  数据类型: ⚠️ 价格区间异常，可能是其他类型数据")
            
            elif symbol == 'CU':
                if df['close'].min() > 20000:
                    print(f"  数据类型: ✅ 主力连续（铜期货价格在2万以上）")
                else:
                    print(f"  数据类型: ⚠️ 价格区间异常")
            
        except Exception as e:
            print(f"{symbol}: 读取错误 - {e}")

def download_real_data_for_verification():
    """下载真实数据用于验证"""
    print("\n=== 下载真实数据验证 ===")
    
    # 测试下载RB 2022年数据
    try:
        df_real = ak.futures_main_sina(symbol="RB0", start_date="20220101", end_date="20221231")
        
        print(f"真实数据列名: {df_real.columns.tolist()}")
        
        # AKShare返回的列名可能是中文
        if '收盘' in df_real.columns:
            close_col = '收盘'
        elif '收盘价' in df_real.columns:
            close_col = '收盘价'
        elif 'close' in df_real.columns:
            close_col = 'close'
        else:
            print(f"无法找到收盘价列，现有列: {df_real.columns.tolist()}")
            return
        
        print(f"\n真实RB 2022年数据:")
        print(f"数据量: {len(df_real)}")
        print(f"价格范围: {df_real[close_col].min():.2f} ~ {df_real[close_col].max():.2f}")
        
        # 抽样显示
        print(f"\n抽样数据:")
        for i in range(min(10, len(df_real))):
            if '日期' in df_real.columns:
                date_str = df_real.iloc[i]['日期']
            elif 'date' in df_real.columns:
                date_str = df_real.iloc[i]['date']
            else:
                date_str = f"第{i+1}行"
            
            print(f"  {date_str}: {df_real.iloc[i][close_col]:.2f}")
        
    except Exception as e:
        print(f"下载真实数据失败: {e}")
        import traceback
        traceback.print_exc()

def compare_real_with_existing():
    """对比真实数据和现有数据"""
    print("\n=== 对比真实数据与现有数据 ===")
    
    # 读取现有RB数据
    existing_path = Path('futures/continuous/RB_main.parquet')
    existing_data = pd.read_parquet(existing_path)
    
    # 获取2022年真实数据
    try:
        real_2022 = ak.futures_main_sina(symbol="RB0", start_date="20220101", end_date="20221231")
        
        # 找到收盘价列
        close_col = None
        for col in ['收盘', '收盘价', 'close']:
            if col in real_2022.columns:
                close_col = col
                break
        
        if close_col:
            print(f"真实2022年数据:")
            print(f"  数据量: {len(real_2022)}")
            print(f"  价格范围: {real_2022[close_col].min():.2f} ~ {real_2022[close_col].max():.2f}")
            
            # 现有数据中的2022年
            existing_2022 = existing_data[
                (existing_data['date'] >= pd.Timestamp('2022-01-01')) & 
                (existing_data['date'] <= pd.Timestamp('2022-12-31'))
            ]
            
            print(f"\n现有数据中的2022年:")
            print(f"  数据量: {len(existing_2022)}")
            print(f"  价格范围: {existing_2022['close'].min():.2f} ~ {existing_2022['close'].max():.2f}")
            
            # 对比抽样
            print(f"\n对比抽样（2022年1月）:")
            
            # 真实数据抽样
            real_sample = real_2022[real_2022['日期'] <= '2022-01-10'].head(5)
            print(f"真实数据:")
            for i, row in real_sample.iterrows():
                print(f"  {row['日期']}: {row[close_col]:.2f}")
            
            # 现有数据抽样
            existing_sample = existing_2022[existing_2022['date'] <= pd.Timestamp('2022-01-10')].head(5)
            print(f"现有数据:")
            for i, row in existing_sample.iterrows():
                print(f"  {row['date'].date()}: {row['close']:.2f}")
        
    except Exception as e:
        print(f"对比失败: {e}")

def main():
    print("开始详细检查期货数据...")
    
    # 1. 测试API
    test_akshare_api()
    
    # 2. 检查现有数据
    check_existing_futures_data()
    
    # 3. 下载真实数据验证
    download_real_data_for_verification()
    
    # 4. 对比验证
    compare_real_with_existing()
    
    print("\n检查完成！")

if __name__ == "__main__":
    main()