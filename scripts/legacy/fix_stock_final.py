import pandas as pd
import pyarrow.parquet as pq
import os
import glob
import numpy as np
import json
from datetime import datetime

def fix_and_verify_stocks():
    stock_dir = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\stock"
    parquet_files = glob.glob(os.path.join(stock_dir, "*.parquet"))
    
    results = []
    
    for file_path in parquet_files[:20]:  # 先测试20个，然后扩展到全部
        try:
            # 读取parquet文件
            df = pd.read_parquet(file_path)
            
            # 获取股票代码
            stock_code = os.path.basename(file_path).replace('.parquet', '')
            
            # 检查列结构
            date_columns = [col for col in df.columns if 'date' in col.lower()]
            close_columns = [col for col in df.columns if 'close' in col.lower()]
            
            date_col = date_columns[0] if date_columns else df.columns[0]
            close_col = close_columns[0] if close_columns else df.columns[-2]  # 通常是倒数第二列
            
            # 确保日期列是datetime类型
            if not pd.api.types.is_datetime64_any_dtype(df[date_col]):
                df[date_col] = pd.to_datetime(df[date_col])
            
            # 随机抽取5天数据
            if df.shape[0] > 5:
                sample_indices = np.random.choice(df.index, size=min(5, df.shape[0]), replace=False)
                sample_data = df.loc[sample_indices]
                
                # 收集验证结果
                validation_samples = []
                for idx, row in sample_data.iterrows():
                    date_val = row[date_col]
                    close_val = row[close_col]
                    
                    validation_samples.append({
                        '日期': date_val.strftime('%Y-%m-%d') if pd.notna(date_val) else 'N/A',
                        '收盘价': f"{close_val:.2f}" if pd.notna(close_val) else 'N/A'
                    })
                
                result = {
                    '股票代码': stock_code,
                    '总数据量': df.shape[0],
                    '价格区间': f"{df[close_col].min():.2f}~{df[close_col].max():.2f}",
                    '数据时间范围': f"{df[date_col].min().date()}~{df[date_col].max().date()}",
                    '随机验证5天数据': validation_samples
                }
                
                results.append(result)
                
                # 保存修复后的文件
                fixed_path = file_path.replace('.parquet', '_fixed.parquet')
                df.to_parquet(fixed_path, index=False)
                print(f"✅ {stock_code}: {df.shape[0]}条数据, 价格{df[close_col].min():.2f}~{df[close_col].max():.2f}")
            else:
                print(f"⚠️ {stock_code}: 数据量不足 {df.shape[0]}条")
                
        except Exception as e:
            print(f"❌ {os.path.basename(file_path)}: 处理失败 - {str(e)}")
            results.append({
                '股票代码': os.path.basename(file_path).replace('.parquet', ''),
                '错误': str(e)
            })
    
    # 保存验证报告
    if results:
        # 将验证数据转换为可序列化的格式
        for result in results:
            if '随机验证5天数据' in result:
                result['随机验证5天数据_json'] = json.dumps(result['随机验证5天数据'], ensure_ascii=False)
        
        report_path = os.path.join(stock_dir, 'stock_verification_final.csv')
        pd.DataFrame(results).to_csv(report_path, index=False, encoding='utf-8-sig')
        print(f"\n📋 验证报告已保存到: {report_path}")
        
        # 打印前10个股票的验证结果
        print("\n" + "="*80)
        print("股票数据验证结果 (前10个)")
        print("="*80)
        
        valid_results = [r for r in results if '错误' not in r]
        for i, result in enumerate(valid_results[:10]):
            print(f"\n{i+1}. {result['股票代码']}")
            print(f"   数据量: {result['总数据量']}条")
            print(f"   时间范围: {result['数据时间范围']}")
            print(f"   价格区间: {result['价格区间']}")
            
            if '随机验证5天数据' in result:
                print("   随机验证5天:")
                for sample in result['随机验证5天数据'][:3]:  # 只显示前3个样本
                    print(f"     {sample['日期']}: {sample['收盘价']}")
        
        print("\n" + "="*80)
        print(f"✅ 已修复并验证 {len(valid_results)}/{len(parquet_files)} 只股票")
    
    return results

if __name__ == "__main__":
    print("开始修复股票数据格式并验证...")
    results = fix_and_verify_stocks()
    print("修复验证完成！")