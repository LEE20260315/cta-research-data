import akshare as ak
import pandas as pd
import os

# 用正确方式获取RB数据
df = ak.futures_main_sina(symbol='RB0', start_date='20220101', end_date='20221231')

# 重命名列为英文
df = df.rename(columns={
    '日期': 'date',
    '开盘价': 'open',
    '最高价': 'high',
    '最低价': 'low',
    '收盘价': 'close',
    '成交量': 'volume',
    '持仓量': 'open_interest',
    '动态结算价': 'settlement'
})

print('=== RB 2022年真实数据 ===')
print('close范围:', df['close'].min(), '~', df['close'].max())
print(df[['date','close']].head(10))

# 保存测试
output_path = r'C:\Users\强\.openakita\workspaces\default\data\cta_research\test_rb_real.parquet'
df.to_parquet(output_path, compression='snappy')
print('已保存到:', output_path)
