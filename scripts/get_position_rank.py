"""持仓排名数据获取 - 完整版"""
import pandas as pd
import akshare as ak
from pathlib import Path
from datetime import datetime, timedelta
import time

base_path = Path(r"C:\Users\强\.openakita\workspaces\default\data\cta_research")
output_path = base_path / "futures" / "position_rank"

# 读取主力合约映射
main_df = pd.read_parquet(base_path / "futures" / "main_contract" / "main_contract_map.parquet")
main_df['date'] = pd.to_datetime(main_df['date'])

# 只处理历史数据（今天之前）
today = datetime.now().date()
main_df = main_df[main_df['date'].dt.date < today]

print(f"总记录数: {len(main_df)}")

all_data = []
success = 0
fail = 0

for idx, row in main_df.iterrows():
    date_str = row['date'].strftime('%Y%m%d')
    contract = row['main_contract']
    symbol = row['symbol']
    
    if idx % 100 == 0:
        print(f"进度: {idx}/{len(main_df)}")
    
    try:
        # 获取多空持仓
        long_df = ak.futures_hold_pos_sina(symbol="多单持仓", contract=contract, date=date_str)
        short_df = ak.futures_hold_pos_sina(symbol="空单持仓", contract=contract, date=date_str)
        
        if not long_df.empty and not short_df.empty:
            # 合并数据
            merged = pd.merge(long_df, short_df, on=['名次', '会员简称'], how='outer')
            merged['date'] = row['date']
            merged['symbol'] = symbol
            merged['main_contract'] = contract
            
            # 重命名
            merged = merged.rename(columns={
                '名次': 'rank',
                '会员简称': 'member',
                '多单持仓': 'long_position',
                '空单持仓': 'short_position',
                '比上交易增减_x': 'long_change',
                '比上交易增减_y': 'short_change'
            })
            
            all_data.append(merged)
            success += 1
        
        time.sleep(0.1)  # 避免请求过快
        
    except Exception as e:
        fail += 1
        if fail % 50 == 0:
            print(f"失败: {fail}")

print(f"\n完成: 成功{success}, 失败{fail}")

if all_data:
    final_df = pd.concat(all_data, ignore_index=True)
    output_file = output_path / "position_rank_all.parquet"
    final_df.to_parquet(output_file, compression='snappy', index=False)
    print(f"保存: {output_file}, {len(final_df)}条")
