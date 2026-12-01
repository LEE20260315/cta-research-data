#!/usr/bin/env python3
"""下载2小时K线数据"""

import akshare as ak
import pandas as pd
import os
from datetime import datetime, timedelta
import time

BASE_PATH = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\futures"
INTRADAY_PATH = os.path.join(BASE_PATH, "intraday")

# 期货品种列表
FUTURES_LIST = [
    # 金属类
    "AU", "AG", "CU", "AL", "ZN", "PB", "NI", "SN", "BC", "SS",
    # 黑色系
    "RB", "HC", "I", "J", "JM", "ZC", "SF", "SM", "SA", "FG",
    # 能源化工
    "SC", "RU", "LU", "FU", "TA", "MA", "EG", "EB", "PP", "L", "V", "PG", "NR",
    # 农产品
    "C", "CS", "A", "B", "M", "Y", "RM", "SR", "CF", "SR", "AP", "PK", "CJ",
    "JD", "LH", "RU",
    # 股指期货
    "IF", "IC", "IH", "IM", "IO",
    # 国债期货
    "TF", "T", "TS", "TL",
    # 油脂油料
    "P", "OI",
    # 其他
    "UR", "SP", "BB", "FB", "LC", "RR"
]

def get_futures_2h(symbol, start_date="20200101", end_date=None):
    """获取期货2小时K线数据"""
    if end_date is None:
        end_date = datetime.now().strftime("%Y%m%d")
    
    try:
        # 使用新浪财经接口获取期货数据
        df = ak.futures_main_sina(symbol=symbol, start_date=start_date, end_date=end_date)
        
        if df is None or df.empty:
            print(f"  {symbol}: 无数据")
            return None
        
        # 重命名列为英文
        column_mapping = {
            '日期': 'date',
            '开盘': 'open',
            '最高': 'high',
            '最低': 'low',
            '收盘': 'close',
            '成交量': 'volume',
            '持仓量': 'open_interest',
            '成交额': 'turnover'
        }
        df = df.rename(columns=column_mapping)
        
        # 确保有date和close列
        if 'date' not in df.columns or 'close' not in df.columns:
            print(f"  {symbol}: 缺少必要列")
            return None
        
        # 过滤有效数据
        df = df[df['close'].notna() & (df['close'] > 0)]
        
        if df.empty:
            print(f"  {symbol}: 无有效数据")
            return None
        
        print(f"  {symbol}: 获取 {len(df)} 条数据, 价格范围 {df['close'].min():.2f} ~ {df['close'].max():.2f}")
        return df
        
    except Exception as e:
        print(f"  {symbol}: 错误 - {str(e)[:50]}")
        return None

def main():
    """主函数"""
    # 确保目录存在
    os.makedirs(INTRADAY_PATH, exist_ok=True)
    
    print("=" * 80)
    print("开始下载2小时K线数据")
    print("=" * 80)
    
    success_count = 0
    fail_count = 0
    
    for symbol in FUTURES_LIST:
        print(f"\n处理品种: {symbol}")
        
        # 获取数据
        df = get_futures_2h(symbol, start_date="20180101")
        
        if df is not None and not df.empty:
            # 保存到parquet文件
            output_file = os.path.join(INTRADAY_PATH, f"{symbol}_2h.parquet")
            df.to_parquet(output_file, index=False)
            success_count += 1
            print(f"  -> 已保存到 {output_file}")
        else:
            fail_count += 1
        
        # 避免请求过快
        time.sleep(0.5)
    
    print("\n" + "=" * 80)
    print(f"下载完成: 成功 {success_count}, 失败 {fail_count}")
    print("=" * 80)

if __name__ == "__main__":
    main()
