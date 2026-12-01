import os
import pandas as pd
import sys

base = 'C:/Users/强/.openakita/workspaces/default/data/cta_research/futures/continuous'
files = [f for f in os.listdir(base) if f.endswith('.parquet')]

results = []
errors = []

for f in sorted(files):
    symbol = f.replace('.parquet', '')
    try:
        df = pd.read_parquet(f'{base}/{f}')
        
        # 检查列名
        if '日期' in df.columns:
            col_date = '日期'
            col_close = '收盘价'
        elif 'date' in df.columns:
            col_date = 'date'
            col_close = 'close'
        else:
            errors.append(f'{symbol}: 列名异常 {df.columns.tolist()}')
            continue
        
        df['年份'] = pd.to_datetime(df[col_date]).dt.year
        years = sorted(df['年份'].unique())
        
        for year in years:
            year_data = df[df['年份'] == year]
            if len(year_data) < 5:
                samples = year_data
            else:
                samples = year_data.sample(5, random_state=year)
            
            prices = samples[col_close].tolist()
            price_str = ', '.join([f'{p:.0f}' for p in prices])
            min_p = year_data[col_close].min()
            max_p = year_data[col_close].max()
            
            results.append(f'{symbol}|{year}|{len(year_data)}天|区间:{min_p:.0f}~{max_p:.0f}|抽样:{price_str}')
    except Exception as e:
        errors.append(f'{symbol}: 错误 - {str(e)}')

# 写入文件
with open('C:/Users/强/.openakita/workspaces/default/data/cta_research/verify_results.txt', 'w', encoding='utf-8') as f:
    f.write('=== 数据验证结果 ===\n\n')
    for r in results:
        f.write(r + '\n')
    f.write('\n=== 错误 ===\n')
    for e in errors:
        f.write(e + '\n')

print(f'完成! 共{len(results)}条记录, {len(errors)}个错误')
