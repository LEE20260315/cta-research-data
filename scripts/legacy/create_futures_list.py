import sqlite3
import pandas as pd
import os

db_path = r"C:\Users\强\.openakita\workspaces\default\data\market\database\futures.db"
conn = sqlite3.connect(db_path)

query = """
SELECT 
    p.code as symbol,
    e.code as exchange,
    p.name,
    p.contract_size as contract_multiplier,
    p.tick_size,
    p.price_unit,
    p.margin_rate as margin_ratio
FROM products p
JOIN exchanges e ON p.exchange_id = e.exchange_id
WHERE e.code IN ('SHFE', 'DCE', 'CZCE', 'CFFEX', 'INE')
ORDER BY e.code, p.code
"""

df = pd.read_sql_query(query, conn)
conn.close()

print(f"读取到 {len(df)} 个期货品种")
print(f"\n交易所分布：")
print(df['exchange'].value_counts())

output_dir = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\futures\basic"
os.makedirs(output_dir, exist_ok=True)

output_path = os.path.join(output_dir, "futures_list.parquet")
df.to_parquet(output_path, compression='snappy', index=False)

print(f"\n✅ 文件已创建：{output_path}")
print(f"文件大小：{os.path.getsize(output_path) / 1024:.2f} KB")
print(f"\n前5条数据：")
print(df.head())
