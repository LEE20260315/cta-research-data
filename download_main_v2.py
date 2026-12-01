import akshare as ak
import pandas as pd

# 测试使用futures_zh_spot接口获取主力合约数据
print("测试获取期货实时行情...")
df = ak.futures_zh_spot(symbol="主力合约")
print(f"成功！行数: {len(df)}")
print(df.head(3))
df.to_parquet('test_spot.parquet', compression='snappy')
print("保存成功！")
