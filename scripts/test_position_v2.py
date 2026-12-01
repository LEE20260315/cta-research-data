"""
持仓排名数据获取
使用主力合约映射表获取每日主力合约的持仓排名
"""
import pandas as pd
import akshare as ak
from pathlib import Path
from datetime import datetime, timedelta

base_path = Path(r"C:\Users\强\.openakita\workspaces\default\data\cta_research")
output_path = base_path / "futures" / "position_rank"
output_path.mkdir(parents=True, exist_ok=True)

# 读取主力合约映射表
main_contract_path = base_path / "futures" / "main_contract" / "main_contract_map.parquet"
main_df = pd.read_parquet(main_contract_path)

print(f"主力合约记录数: {len(main_df)}")

# 测试最近一个交易日
latest_date = main_df['date'].max()
latest_contract = main_df[main_df['date'] == latest_date]['main_contract'].iloc[0]

print(f"\n测试日期: {latest_date}")
print(f"主力合约: {latest_contract}")

# 格式化日期
date_str = latest_date.strftime('%Y%m%d')

try:
    # 获取多单持仓
    long_df = ak.futures_hold_pos_sina(symbol="多单持仓", contract=latest_contract, date=date_str)
    print(f"\n多单持仓: {len(long_df)} 条")
    print(long_df.head())
    
    # 获取空单持仓
    short_df = ak.futures_hold_pos_sina(symbol="空单持仓", contract=latest_contract, date=date_str)
    print(f"\n空单持仓: {len(short_df)} 条")
    
except Exception as e:
    print(f"失败: {e}")
