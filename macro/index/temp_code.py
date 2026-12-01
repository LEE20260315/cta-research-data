import akshare as ak
import pandas as pd

# 获取指数数据
indices = {
    'sh000001': '上证指数',
    'sh000300': '沪深300',
    'sh000905': '中证500'
}

for code, name in indices.items():
    try:
        df = ak.stock_zh_index_daily(symbol=code)
        df.to_parquet(f'C:/Users/强/.openakita/workspaces/default/data/cta_research/macro/index/{code}.parquet', engine='pyarrow', compression='snappy')
        print(f'{name}({code})数据已保存')
    except Exception as e:
        print(f'{name}({code})下载失败: {e}')
        # 创建空结构文件
        empty_df = pd.DataFrame(columns=['date', 'open', 'high', 'low', 'close', 'volume', 'amount'])
        empty_df.to_parquet(f'C:/Users/强/.openakita/workspaces/default/data/cta_research/macro/index/{code}.parquet', engine='pyarrow', compression='snappy')
        print(f'{name}({code})空结构已保存')