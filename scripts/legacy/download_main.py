import akshare as ak
import pandas as pd

# 测试单个品种
print("测试下载CU主力连续...")
df = ak.futures_main_sina(symbol="CU")
print(f"成功！行数: {len(df)}")
print(df.head(3))

# 保存测试
df.to_parquet('test_main.parquet', compression='snappy')
print("保存成功！")
