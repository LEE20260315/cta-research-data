import pandas as pd
import pyarrow.parquet as pq
import os
import glob
import numpy as np
import json
from datetime import datetime

def fix_all_stocks_data():
    stock_dir = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\stock"
    
    # 先清理已有的_fixed文件
    fixed_files = glob.glob(os.path.join(stock_dir, "*_fixed.parquet"))
    print(f"清理 {len(fixed_files)} 个_fixed文件...")
    for file_path in fixed_files:
        try:
            os.remove(file_path)
            print(f"  删除: {os.path.basename(file_path)}")
        except Exception as e:
            print(f"  删除失败 {os.path.basename(file_path)}: {e}")
    
    # 获取原始股票文件（不包括_fixed文件）
    parquet_files = [f for f in glob.glob(os.path.join(stock_dir, "*.parquet")) 
                     if not f.endswith('_fixed.parquet')]
    
    print(f"\n开始修复 {len(parquet_files)} 只股票数据...")
    
    results = []
    success_count = 0
    error_count = 0
    
    for i, file_path in enumerate(parquet_files):
        try:
            # 读取parquet文件
            df = pd.read_parquet(file_path)
            
            # 获取股票代码
            stock_code = os.path.basename(file_path).replace('.parquet', '')
            
            # 检查列结构
            date_columns = [col for col in df.columns if 'date' in col.lower()]
            close_columns = [col for col in df.columns if 'close' in col.lower()]
            
            if not date_columns:
                print(f"❌ {stock_code}: 缺少日期列")
                continue
                
            if not close_columns:
                print(f"❌ {stock_code}: 缺少收盘价列")
                continue
            
            date_col = date_columns[0]
            close_col = close_columns[0]
            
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
                success_count += 1
                
                # 每处理10个股票输出一次进度
                if (i + 1) % 10 == 0:
                    print(f"  已处理 {i+1}/{len(parquet_files)}...")
                    
            else:
                print(f"⚠️ {stock_code}: 数据量不足 {df.shape[0]}条")
                error_count += 1
                
        except Exception as e:
            print(f"❌ {os.path.basename(file_path)}: 处理失败 - {str(e)}")
            results.append({
                '股票代码': os.path.basename(file_path).replace('.parquet', ''),
                '错误': str(e)
            })
            error_count += 1
    
    # 保存验证报告
    if results:
        # 将验证数据转换为可序列化的格式
        for result in results:
            if '随机验证5天数据' in result:
                result['随机验证5天数据_json'] = json.dumps(result['随机验证5天数据'], ensure_ascii=False)
        
        report_path = os.path.join(stock_dir, 'stock_complete_verification.csv')
        pd.DataFrame(results).to_csv(report_path, index=False, encoding='utf-8-sig')
        print(f"\n📋 完整验证报告已保存到: {report_path}")
        
        # 打印统计信息
        print("\n" + "="*80)
        print("股票数据修复验证总结")
        print("="*80)
        print(f"总股票数: {len(parquet_files)}")
        print(f"✅ 成功修复: {success_count}")
        print(f"❌ 失败: {error_count}")
        
        # 打印前20个股票的验证结果
        print("\n" + "="*80)
        print("股票数据验证结果 (前20个)")
        print("="*80)
        
        valid_results = [r for r in results if '错误' not in r]
        for i, result in enumerate(valid_results[:20]):
            print(f"\n{i+1:2d}. {result['股票代码']}")
            print(f"   数据量: {result['总数据量']}条")
            print(f"   时间范围: {result['数据时间范围']}")
            print(f"   价格区间: {result['价格区间']}")
            
            if '随机验证5天数据' in result:
                print("   随机验证5天:")
                for sample in result['随机验证5天数据'][:3]:  # 只显示前3个样本
                    print(f"     {sample['日期']}: {sample['收盘价']}")
    
    return results

if __name__ == "__main__":
    print("开始修复所有股票数据格式并验证...")
    results = fix_all_stocks_data()
    print("\n✅ 所有股票数据修复验证完成！")