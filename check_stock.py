import pandas as pd
import pyarrow.parquet as pq
import os

# 测试读取一个股票文件
stock_file = r'stock\sh600519.parquet'
try:
    df = pd.read_parquet(stock_file)
    print(f'文件: {stock_file}')
    print(f'数据形状: {df.shape}')
    print(f'列名: {list(df.columns)}')
    print(f'数据类型: {df.dtypes}')
    print('\n前5行数据:')
    print(df.head())
    
    # 检查是否有close列
    close_columns = [col for col in df.columns if 'close' in col.lower()]
    if close_columns:
        close_col = close_columns[0]
        print(f'\n收盘价统计:')
        print(f'最小值: {df[close_col].min():.2f}')
        print(f'最大值: {df[close_col].max():.2f}')
        print(f'平均值: {df[close_col].mean():.2f}')
    else:
        print('\n⚠️ 没有找到close列！')
        
except Exception as e:
    print(f'读取失败: {e}')