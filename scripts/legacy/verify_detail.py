"""
详细验证每个品种每个年份的5天数据
"""
import pandas as pd
import os
import random

base_path = r"C:\Users\强\.openakita\workspaces\default\data\cta_research"
random.seed(42)

# 获取所有品种
files = sorted([f.replace('_main.parquet', '') for f in os.listdir(f"{base_path}/futures/continuous") if f.endswith('_main.parquet')])

# 定义合理价格区间（最大合理价格）
# 注意：有些品种是按吨计价的（铜、铝、锌、镍等），价格本来就高
reasonable_max = {
    'AG': 10000,   # 白银（可能更高）
    'AL': 40000,   # 铝
    'AU': 2000,    # 黄金
    'CU': 150000,  # 铜
    'NI': 300000,  # 镍
    'SN': 500000,  # 锡
    'ZN': 50000,   # 锌
    'PB': 30000,   # 铅
    'BC': 150000,  # 铜
}

print(f"{'品种':<6} {'年份':<6} {'抽样日期':<12} {'收盘价':<10} {'状态'}")
print("=" * 70)

abnormal_count = 0
total_check = 0

for symbol in files:
    try:
        df = pd.read_parquet(f"{base_path}/futures/continuous/{symbol}_main.parquet")
        df['date'] = pd.to_datetime(df['date'])
        df['year'] = df['date'].dt.year
        
        years = sorted(df['year'].unique())
        
        for year in years:
            df_year = df[df['year'] == year]
            if len(df_year) < 5:
                continue
            
            # 随机抽5天
            sample = df_year.sample(min(5, len(df_year)), random_state=hash(f"{symbol}{year}") % 1000)
            
            # 检查是否异常
            max_reasonable = reasonable_max.get(symbol, 10000)
            is_abnormal = df['close'].max() > max_reasonable
            
            for _, row in sample.iterrows():
                total_check += 1
                status = "" if not is_abnormal else "⚠️"
                if is_abnormal and row['close'] > max_reasonable:
                    status = "❌"
                    abnormal_count += 1
            
            # 只显示每年份的第一条作为代表
            first_sample = sample.iloc[0]
            close_price = first_sample['close']
            date_str = first_sample['date'].strftime('%Y-%m-%d')
            
            if is_abnormal:
                print(f"{symbol:<6} {year:<6} {date_str:<12} {close_price:<10.2f} ⚠️ 价格>{max_reasonable}")
            elif total_check % 50 == 0:  # 每50条显示一条，避免刷屏
                print(f"{symbol:<6} {year:<6} {date_str:<12} {close_price:<10.2f} ✅")
                
    except Exception as e:
        print(f"{symbol}: 错误 - {e}")

print(f"\n总共检查: {total_check} 条数据")

# 单独检查RB、IO、SAH、SX这些关键品种
print("\n" + "=" * 70)
print("关键品种详细验证（RB/IO/SAH/SX）")
print("=" * 70)

for symbol in ['RB', 'IO', 'SAH', 'SX', 'CFX']:
    try:
        df = pd.read_parquet(f"{base_path}/futures/continuous/{symbol}_main.parquet")
        df['date'] = pd.to_datetime(df['date'])
        df['year'] = df['date'].dt.year
        
        print(f"\n=== {symbol} ===")
        print(f"数据量: {len(df)}, 年份: {df['year'].min()} ~ {df['year'].max()}")
        print(f"价格区间: {df['close'].min():.2f} ~ {df['close'].max():.2f}")
        
        # 抽查2022年
        df_2022 = df[df['year'] == 2022]
        if len(df_2022) > 0:
            sample = df_2022.sample(min(5, len(df_2022)), random_state=42)
            print(f"\n2022年抽样:")
            for _, row in sample.iterrows():
                print(f"  {row['date'].strftime('%Y-%m-%d')}: 收盘价={row['close']:.2f}")
    except Exception as e:
        print(f"\n=== {symbol} === 错误: {e}")
