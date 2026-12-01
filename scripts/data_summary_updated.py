import pandas as pd
import numpy as np
import os
import glob

def generate_data_summary():
    """生成数据汇总报告"""
    # 定义路径
    daily_dir = "../futures/continuous"
    weekly_dir = "../futures/weekly"
    
    # 存储结果
    summary_data = []
    
    # 处理日K数据
    daily_files = glob.glob(os.path.join(daily_dir, "*_main.parquet"))
    print(f"找到 {len(daily_files)} 个日K文件")
    
    # 处理周K数据
    weekly_files = glob.glob(os.path.join(weekly_dir, "*_weekly.parquet"))
    print(f"找到 {len(weekly_files)} 个周K文件")
    
    # 检查铜品种作为示例
    cu_daily_path = os.path.join(daily_dir, "CU_main.parquet")
    cu_weekly_path = os.path.join(weekly_dir, "CU_weekly.parquet")
    
    if os.path.exists(cu_daily_path):
        df_daily = pd.read_parquet(cu_daily_path)
        print(f"\n铜品种日K数据:")
        print(f"  - 记录数: {len(df_daily)}")
        print(f"  - 时间范围: {df_daily.index.min() if 'date' not in df_daily.columns else df_daily['date'].min()} 到 {df_daily.index.max() if 'date' not in df_daily.columns else df_daily['date'].max()}")
        print(f"  - 字段: {list(df_daily.columns)}")
    
    if os.path.exists(cu_weekly_path):
        df_weekly = pd.read_parquet(cu_weekly_path)
        print(f"\n铜品种周K数据:")
        print(f"  - 记录数: {len(df_weekly)}")
        print(f"  - 时间范围: {df_weekly['date'].min()} 到 {df_weekly['date'].max()}")
        print(f"  - 字段: {list(df_weekly.columns)}")
    
    print("\n数据汇总完成!")

if __name__ == "__main__":
    generate_data_summary()