import akshare as ak
import pandas as pd
import os

# 67个期货品种代码
SYMBOLS = [
    'AG', 'AL', 'AO', 'AP', 'AU', 'A', 'BB', 'BC', 'B', 'CFX', 'CF', 'CJ', 'CS', 
    'CU', 'C', 'EB', 'EG', 'FB', 'FG', 'FU', 'HC', 'IC', 'IF', 'IM', 'IO', 'I', 
    'JD', 'JM', 'J', 'LC', 'LH', 'LU', 'L', 'MA', 'M', 'NI', 'NR', 'PB', 'PG', 
    'PK', 'PP', 'RB', 'RM', 'RR', 'RU', 'SAH', 'SA', 'SC', 'SF', 'SI', 'SM', 'SN', 
    'SP', 'SR', 'SS', 'SX', 'TA', 'TF', 'TL', 'TS', 'T', 'UR', 'V', 'Y', 'ZC', 'ZN'
]

OUTPUT_DIR = r'C:\Users\强\.openakita\workspaces\default\data\cta_research\futures\continuous'

# 列名映射
COLUMN_MAP = {
    '日期': 'date',
    '开盘价': 'open',
    '最高价': 'high',
    '最低价': 'low',
    '收盘价': 'close',
    '成交量': 'volume',
    '持仓量': 'open_interest',
    '动态结算价': 'settlement'
}

print("=== 重新下载67个品种真实数据 ===\n")

success_count = 0
fail_count = 0

for symbol in SYMBOLS:
    try:
        # 获取主力连续合约数据
        df = ak.futures_main_sina(symbol=symbol + '0')
        
        # 重命名列
        df = df.rename(columns=COLUMN_MAP)
        
        # 添加品种代码
        df['symbol'] = symbol
        df['main_contract'] = symbol + '0000'
        
        # 保存
        output_path = os.path.join(OUTPUT_DIR, f'{symbol}_main.parquet')
        df.to_parquet(output_path, compression='snappy')
        
        # 验证2022年数据
        df_2022 = df[df['date'].astype(str).str.startswith('2022')]
        if len(df_2022) > 0:
            print(f"✓ {symbol}: {len(df)}条, 2022年范围 {df_2022['close'].min():.0f}~{df_2022['close'].max():.0f}")
        else:
            print(f"✓ {symbol}: {len(df)}条 (无2022年数据)")
        
        success_count += 1
        
    except Exception as e:
        print(f"✗ {symbol}: 失败 - {str(e)[:50]}")
        fail_count += 1

print(f"\n=== 完成 ===")
print(f"成功: {success_count}")
print(f"失败: {fail_count}")
