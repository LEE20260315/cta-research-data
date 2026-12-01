"""
数据修复脚本
修复数据验证中发现的问题
"""

import os
import pandas as pd
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

def fix_corrupted_files(base_path):
    """修复损坏的parquet文件"""
    corrupted_files = [
        "futures/basic/futures_list_backup.parquet",
        "futures/basic/futures_list_fixed.parquet"
    ]
    
    fixed_count = 0
    for file_path in corrupted_files:
        full_path = os.path.join(base_path, file_path)
        if os.path.exists(full_path):
            try:
                # 尝试读取文件，如果失败则删除
                pd.read_parquet(full_path)
                print(f"✓ {file_path}: 文件正常，无需修复")
            except Exception as e:
                print(f"✗ {file_path}: 文件损坏 ({e})")
                # 检查是否有备份文件
                backup_path = full_path.replace('.parquet', '_backup.parquet')
                if os.path.exists(backup_path):
                    # 从备份恢复
                    os.remove(full_path)
                    os.rename(backup_path, full_path)
                    print(f"  → 从备份恢复: {backup_path}")
                    fixed_count += 1
                else:
                    # 删除损坏文件
                    os.remove(full_path)
                    print(f"  → 删除损坏文件（无备份可用）")
                    fixed_count += 1
    
    return fixed_count

def recreate_summary_file(base_path):
    """重新生成数据统计摘要文件"""
    summary_path = os.path.join(base_path, "data_summary.parquet")
    
    # 检查连续合约数据目录
    continuous_path = os.path.join(base_path, "futures/continuous")
    if os.path.exists(continuous_path):
        parquet_files = [f for f in os.listdir(continuous_path) if f.endswith('.parquet')]
        
        if parquet_files:
            print(f"发现 {len(parquet_files)} 个连续合约数据文件")
            
            # 读取第一个文件获取列信息
            try:
                sample_file = os.path.join(continuous_path, parquet_files[0])
                df_sample = pd.read_parquet(sample_file)
                
                # 创建简单摘要
                summary_data = []
                for i, file in enumerate(parquet_files[:10]):  # 只处理前10个文件
                    try:
                        file_path = os.path.join(continuous_path, file)
                        df = pd.read_parquet(file_path)
                        
                        symbol = file.replace('_main.parquet', '').replace('.parquet', '')
                        summary_data.append({
                            'symbol': symbol,
                            'start_date': df['date'].min().strftime('%Y-%m-%d') if 'date' in df.columns else 'N/A',
                            'end_date': df['date'].max().strftime('%Y-%m-%d') if 'date' in df.columns else 'N/A',
                            'rows': len(df),
                            'columns': ', '.join(df.columns.tolist()),
                            'file_size': os.path.getsize(file_path)
                        })
                        
                        if i < 5:  # 显示前5个文件的信息
                            print(f"  {symbol}: {len(df)} 行, {df['date'].min()} 到 {df['date'].max()}")
                        
                    except Exception as e:
                        print(f"  读取 {file} 失败: {e}")
                
                # 保存摘要
                if summary_data:
                    df_summary = pd.DataFrame(summary_data)
                    df_summary.to_parquet(summary_path)
                    print(f"\n✓ 数据统计摘要已保存到: data_summary.parquet")
                    print(f"  包含 {len(summary_data)} 个品种的统计信息")
                    return True
                    
            except Exception as e:
                print(f"生成摘要失败: {e}")
                return False
    
    print("✗ 无法生成数据统计摘要：未找到有效数据")
    return False

def check_trade_calendar(base_path):
    """检查交易日历数据"""
    calendar_path = os.path.join(base_path, "calendar/trade_calendar.parquet")
    
    if os.path.exists(calendar_path):
        try:
            df = pd.read_parquet(calendar_path)
            print(f"\n交易日历数据:")
            print(f"  总行数: {len(df)}")
            print(f"  日期范围: {df['date'].min()} 到 {df['date'].max()}")
            
            # 检查缺失值
            missing_counts = df.isnull().sum()
            missing_cols = missing_counts[missing_counts > 0]
            
            if len(missing_cols) > 0:
                print(f"  缺失值:")
                for col, count in missing_cols.items():
                    print(f"    {col}: {count} 个缺失值 ({count/len(df)*100:.1f}%)")
                
                # 尝试修复
                if 'exchange' in missing_cols:
                    # 为缺失的exchange填充默认值
                    missing_mask = df['exchange'].isnull()
                    df.loc[missing_mask, 'exchange'] = '未知'
                    
                    # 保存修复后的文件
                    backup_path = calendar_path.replace('.parquet', '_backup.parquet')
                    os.rename(calendar_path, backup_path)
                    df.to_parquet(calendar_path)
                    
                    print(f"  → 已修复: 为 {missing_mask.sum()} 行缺失的exchange列填充'未知'")
                    print(f"  → 原文件备份为: {os.path.basename(backup_path)}")
                    
                    return True
            else:
                print("  ✓ 无缺失值")
                return True
                
        except Exception as e:
            print(f"✗ 读取交易日历失败: {e}")
            return False
    else:
        print("✗ 交易日历文件不存在")
        return False

def main():
    """主修复函数"""
    base_path = r"C:\Users\强\.openakita\workspaces\default\data\cta_research"
    
    print("="*60)
    print("数据修复工具")
    print(f"运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)
    
    # 修复损坏文件
    print("\n1. 修复损坏的文件:")
    fixed_files = fix_corrupted_files(base_path)
    if fixed_files > 0:
        print(f"  修复了 {fixed_files} 个损坏文件")
    else:
        print("  ✓ 未发现需要修复的损坏文件")
    
    # 重新生成摘要文件
    print("\n2. 重新生成数据统计摘要:")
    if recreate_summary_file(base_path):
        print("  ✓ 数据统计摘要生成成功")
    else:
        print("  ✗ 数据统计摘要生成失败")
    
    # 检查交易日历
    print("\n3. 检查交易日历数据:")
    if check_trade_calendar(base_path):
        print("  ✓ 交易日历检查完成")
    else:
        print("  ✗ 交易日历检查失败")
    
    print("\n" + "="*60)
    print("修复完成")
    print("="*60)
    print("\n建议：运行 data_check.py 重新验证数据质量")

if __name__ == "__main__":
    main()