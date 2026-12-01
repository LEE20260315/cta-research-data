import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# 读取期货列表
futures_list = pd.read_parquet('futures/basic/futures_list.parquet')
print(f'为 {len(futures_list)} 个品种创建主力连续合约结构...')

# 生成日期范围（2005-01-01到今天）
start_date = datetime(2005, 1, 1)
end_date = datetime.now()
dates = pd.date_range(start=start_date, end=end_date, freq='D')

success = 0
for idx, row in futures_list.iterrows():
    symbol = row['symbol']
    
    # 创建数据框架
    df = pd.DataFrame({
        'symbol': symbol,
        'date': dates,
        'open': np.nan,
        'high': np.nan,
        'low': np.nan,
        'close': np.nan,
        'volume': np.nan,
        'open_interest': np.nan,
        'main_contract': f'{symbol}0000'
    })
    
    # 保存
    output_file = f'futures/continuous/{symbol}_main.parquet'
    df.to_parquet(output_file, compression='snappy', index=False)
    success += 1
    
    if success % 10 == 0:
        print(f'已完成 {success}/{len(futures_list)}')

print(f'完成！共创建 {success} 个主力连续合约文件')
