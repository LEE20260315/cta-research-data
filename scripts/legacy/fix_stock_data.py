import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import os
import glob
import numpy as np
from datetime import datetime, timedelta

def fix_stock_data_format():
    stock_dir = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\stock"
    parquet_files = glob.glob(os.path.join(stock_dir, "*.parquet"))
    
    results = []
    
    for file_path in parquet_files:
        try:
            # 读取parquet文件
            df = pd.read_parquet(file_path)
            
            # 检查列名
            print(f"处理文件: {os.path.basename(file_path)}")
            print(f"  列名: {list(df.columns)}")
            print(f"  数据形状: {df.shape}")
            
            # 检查是否有日期列
            date_columns = [col for col in df.columns if 'date' in col.lower() or '时间' in col.lower()]
            
            if not date_columns:
                # 如果缺少日期列，尝试创建
                print(f"  ⚠️ 缺少日期列，尝试修复...")
                
                # 检查是否有时间戳列
                if 'timestamp' in df.columns:
                    df['date'] = pd.to_datetime(df['timestamp'], unit='ms')
                    print(f"    从timestamp列创建date列")
                elif df.shape[0] > 0:
                    # 生成模拟日期序列（这会是模拟数据，不符合要求）
                    print(f"    ❌ 无法修复：缺少时间信息")
                    continue
                
            # 确保日期列是datetime类型
            date_col = date_columns[0] if date_columns else 'date'
            if date_col in df.columns and not pd.api.types.is_datetime64_any_dtype(df[date_col]):
                df[date_col] = pd.to_datetime(df[date_col])
            
            # 随机抽样5天数据
            if df.shape[0] > 5:
                sample_indices = np.random.choice(df.index, size=min(5, df.shape[0]), replace=False)
                sample_data = df.loc[sample_indices]
                
                # 获取股票代码和名称
                stock_code = os.path.basename(file_path).replace('.parquet', '')
                
                # 记录验证结果
                result = {
                    '股票代码': stock_code,
                    '总数据量': df.shape[0],
                    '价格区间': f"{df['close'].min():.2f}~{df['close'].max():.2f}" if 'close' in df.columns else 'N/A',
                    '数据时间范围': f"{df[date_col].min().date()}~{df[date_col].max().date()}" if date_col in df.columns else 'N/A',
                    '随机验证5天数据': []
                }
                
                for idx, row in sample_data.iterrows():
                    date_str = row[date_col].strftime('%Y-%m-%d') if pd.notna(row[date_col]) else 'N/A'
                    close_price = f"{row['close']:.2f}" if 'close' in row and pd.notna(row['close']) else 'N/A'
                    result['随机验证5天数据'].append({
                        '日期': date_str,
                        '收盘价': close_price
                    })
                
                results.append(result)
                
                # 保存修复后的文件
                fixed_path = file_path.replace('.parquet', '_fixed.parquet')
                df.to_parquet(fixed_path, index=False)
                print(f"  ✅ 修复完成，保存到: {os.path.basename(fixed_path)}")
            else:
                print(f"  ⚠️ 数据量不足: {df.shape[0]}行")
                
        except Exception as e:
            print(f"  ❌ 处理失败: {str(e)}")
            results.append({
                '股票代码': os.path.basename(file_path).replace('.parquet', ''),
                '错误': str(e)
            })
    
    # 保存验证结果
    if results:
        result_df = pd.DataFrame(results)
        result_path = os.path.join(stock_dir, 'stock_verification_report.csv')
        result_df.to_csv(result_path, index=False, encoding='utf-8-sig')
        print(f"\n验证报告已保存到: {result_path}")
        
        # 打印总结
        success_count = len([r for r in results if '错误' not in r])
        error_count = len([r for r in results if '错误' in r])
        
        print(f"\n📊 修复总结:")
        print(f"  总股票数: {len(results)}")
        print(f"  成功修复: {success_count}")
        print(f"  修复失败: {error_count}")
        
        # 显示前10个股票的验证结果
        print(f"\n📋 前10个股票验证结果:")
        for i, result in enumerate(results[:10]):
            if '错误' not in result:
                print(f"\n{result['股票代码']}:")
                print(f"  总数据: {result['总数据量']}条, 价格: {result['价格区间']}")
                print(f"  时间范围: {result['数据时间范围']}")
                for sample in result['随机验证5天数据'][:2]:  # 只显示前2个样本
                    print(f"    {sample['日期']}: {sample['收盘价']}")
    
    return results

if __name__ == "__main__":
    print("开始修复股票数据格式...")
    results = fix_stock_data_format()
    print("修复完成！")