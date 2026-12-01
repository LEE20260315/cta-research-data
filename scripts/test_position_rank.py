"""测试持仓排名数据获取"""
import pandas as pd
import akshare as ak
from pathlib import Path

base_path = Path(r"C:\Users\强\.openakita\workspaces\default\data\cta_research")
output_path = base_path / "futures" / "position_rank"
output_path.mkdir(parents=True, exist_ok=True)

# 测试单个品种
symbol = "CU"
print(f"测试获取 {symbol} 持仓排名...")

try:
    df = ak.futures_hold_pos_sina(symbol=symbol)
    print(f"获取成功: {len(df)} 条记录")
    print(df.head())
    print(f"\n字段: {df.columns.tolist()}")
    
    # 保存
    output_file = output_path / f"{symbol}_position_rank.parquet"
    df.to_parquet(output_file, compression='snappy', index=False)
    print(f"\n保存成功: {output_file}")
    
except Exception as e:
    print(f"失败: {e}")
