"""持仓排名数据获取 - 修复版"""
import pandas as pd
import akshare as ak
from pathlib import Path

base_path = Path(r"C:\Users\强\.openakita\workspaces\default\data\cta_research")
output_path = base_path / "futures" / "position_rank"
output_path.mkdir(parents=True, exist_ok=True)

# 读取主力合约映射
main_df = pd.read_parquet(base_path / "futures" / "main_contract" / "main_contract_map.parquet")

# 转换日期格式
main_df['date'] = pd.to_datetime(main_df['date'])
latest_date = main_df['date'].max()
latest_row = main_df[main_df['date'] == latest_date].iloc[0]

date_str = latest_date.strftime('%Y%m%d')
contract = latest_row['main_contract']

print(f"测试: {date_str} - {contract}")

try:
    # 获取多空持仓
    long_df = ak.futures_hold_pos_sina(symbol="多单持仓", contract=contract, date=date_str)
    short_df = ak.futures_hold_pos_sina(symbol="空单持仓", contract=contract, date=date_str)
    
    print(f"多单: {len(long_df)} 条")
    print(f"空单: {len(short_df)} 条")
    print(long_df.head())
    
except Exception as e:
    print(f"失败: {e}")
