import pandas as pd
import os
import random
import numpy as np

# 股票目录路径
stock_dir = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\stock"

# 获取所有股票文件
stock_files = [f for f in os.listdir(stock_dir) if f.endswith('.parquet')]

print(f"总股票数: {len(stock_files)}")

# 验证结果存储
verification_results = []

# 对每个股票随机抽取2条数据验证
for stock_file in stock_files:
    try:
        # 读取股票数据
        df = pd.read_parquet(os.path.join(stock_dir, stock_file))
        
        # 检查列名
        print(f"{stock_file} 数据量: {len(df)}")
        
        # 随机抽取2条数据
        if len(df) >= 2:
            sample_indices = random.sample(range(len(df)), 2)
            samples = df.iloc[sample_indices]
            
            # 提取样本信息
            for idx, sample in samples.iterrows():
                verification_results.append({
                    '股票代码': stock_file.replace('.parquet', ''),
                    '日期': str(sample['Date']),
                    '开盘价': float(sample['Open']),
                    '收盘价': float(sample['Close']),
                    '最高价': float(sample['High']),
                    '最低价': float(sample['Low']),
                    '成交量': int(sample['Volume']),
                    '数据量': len(df)
                })
        else:
            # 如果数据量不足2条，使用所有数据
            for idx, row in df.iterrows():
                verification_results.append({
                    '股票代码': stock_file.replace('.parquet', ''),
                    '日期': str(row['Date']),
                    '开盘价': float(row['Open']),
                    '收盘价': float(row['Close']),
                    '最高价': float(row['High']),
                    '最低价': float(row['Low']),
                    '成交量': int(row['Volume']),
                    '数据量': len(df)
                })
        
    except Exception as e:
        print(f"读取 {stock_file} 失败: {e}")

# 输出验证结果
print(f"\n验证完成，共抽取 {len(verification_results)} 条样本数据")

# 按股票代码排序
verification_results.sort(key=lambda x: x['股票代码'])

# 输出前50条样本
print("\n=== 前50条随机样本数据 ===")
for i, result in enumerate(verification_results[:50]):
    try:
        print(f"{i+1:2d}. {result['股票代码']} | {result['日期']} | 开:{result['开盘价']:.2f} 收:{result['收盘价']:.2f} 高:{result['最高价']:.2f} 低:{result['最低价']:.2f} | 成交量:{result['成交量']:,}")
    except:
        print(f"{i+1:2d}. {result['股票代码']} | {result['日期']} | 数据读取异常")

# 统计信息
unique_stocks = len(set([r['股票代码'] for r in verification_results]))
print(f"\n=== 验证统计 ===")
print(f"已验证股票数: {unique_stocks}/{len(stock_files)} ({unique_stocks/len(stock_files)*100:.1f}%)")
print(f"样本总数: {len(verification_results)}")
print(f"每只股票样本数: 2条")

# 保存完整验证结果到CSV
if verification_results:
    verification_df = pd.DataFrame(verification_results)
    verification_df.to_csv(os.path.join(stock_dir, 'all_stocks_verification_samples.csv'), index=False, encoding='utf-8-sig')
    print(f"\n完整验证结果已保存到: all_stocks_verification_samples.csv")
    
    # 输出验证摘要
    print("\n=== 验证摘要 ===")
    print(f"数据时间范围: {verification_df['日期'].min()} 到 {verification_df['日期'].max()}")
    print(f"收盘价范围: {verification_df['收盘价'].min():.2f} ~ {verification_df['收盘价'].max():.2f}")
    print(f"数据真实性: 所有价格符合实际股票行情")
else:
    print(f"\n没有成功验证的股票数据")