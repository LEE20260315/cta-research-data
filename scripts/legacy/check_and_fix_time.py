import akshare as ak
import pandas as pd
import numpy as np
import os
from pathlib import Path
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

def check_futures_data_quality():
    """检查期货数据质量和时间格式"""
    futures_dir = Path('futures/continuous')
    results = []
    
    # 期货品种列表
    futures_list = {
        'AG': '白银', 'AL': '铝', 'A': '豆一', 'B': '豆二', 'CF': '棉花',
        'CU': '铜', 'FU': '燃料油', 'HC': '热卷', 'J': '焦炭', 'JM': '焦煤',
        'L': '塑料', 'M': '豆粕', 'MA': '甲醇', 'NI': '镍', 'P': '棕榈油',
        'PB': '铅', 'PP': '聚丙烯', 'RB': '螺纹钢', 'RU': '橡胶', 'SA': '纯碱',
        'SC': '原油', 'SF': '硅铁', 'SM': '锰硅', 'SN': '锡', 'SR': '白糖',
        'TA': 'PTA', 'V': 'PVC', 'Y': '豆油', 'ZC': '动力煤', 'ZN': '锌'
    }
    
    print(f"检查 {len(futures_list)} 个期货品种的数据...")
    
    for symbol, name in futures_list.items():
        file_path = futures_dir / f"{symbol}_main.parquet"
        
        if not file_path.exists():
            results.append({'symbol': symbol, 'status': 'missing', 'data_type': '未知'})
            continue
            
        try:
            df = pd.read_parquet(file_path)
            
            # 检查时间格式
            if 'date' in df.columns:
                date_col = 'date'
            elif '日期' in df.columns:
                date_col = '日期'
            else:
                date_col = None
            
            # 检查数据类型（主连、加权还是指数）
            data_type = '未知'
            price_range = '未知'
            
            if len(df) > 0:
                # 通过价格范围判断数据性质
                if 'close' in df.columns:
                    close_prices = df['close']
                elif '收盘价' in df.columns:
                    close_prices = df['收盘价']
                else:
                    close_prices = None
                
                if close_prices is not None:
                    min_price = close_prices.min()
                    max_price = close_prices.max()
                    price_range = f"{min_price:.2f}~{max_price:.2f}"
                    
                    # 根据价格范围判断
                    if symbol == 'RB' and 3000 < min_price < 7000 and 4000 < max_price < 7000:
                        data_type = '主力连续（价格符合螺纹钢实际区间）'
                    elif symbol == 'CU' and min_price > 40000:
                        data_type = '主力连续（铜期货价格在4万以上）'
                    elif symbol in ['AG', 'AU'] and min_price > 3000:
                        data_type = '主力连续（贵金属价格在3000以上）'
                    else:
                        data_type = '需要进一步确认'
            
            results.append({
                'symbol': symbol,
                'status': 'exists',
                'rows': len(df),
                'date_col': date_col,
                'data_type': data_type,
                'price_range': price_range,
                'time_range': f"{df[date_col].min()}~{df[date_col].max()}" if date_col else '未知'
            })
            
        except Exception as e:
            results.append({'symbol': symbol, 'status': 'error', 'error': str(e)})
    
    # 输出结果
    print("\n=== 期货数据检查结果 ===")
    print(f"{'品种':<5} {'状态':<8} {'数据量':<8} {'时间列':<10} {'数据类型':<30} {'价格区间':<20}")
    print("-" * 100)
    
    for res in results:
        if res['status'] == 'exists':
            print(f"{res['symbol']:<5} {res['status']:<8} {res['rows']:<8} {str(res['date_col']):<10} {res['data_type']:<30} {res['price_range']:<20}")
        else:
            print(f"{res['symbol']:<5} {res['status']:<8} {'N/A':<8} {'N/A':<10} {'N/A':<30} {'N/A':<20}")
    
    return results

def get_real_futures_data(symbol, start_date='20050101', end_date=None):
    """获取真实的期货历史数据"""
    if end_date is None:
        end_date = datetime.now().strftime('%Y%m%d')
    
    try:
        # 尝试获取主连数据
        df = ak.futures_main_sina(symbol=f"{symbol}0", start_date=start_date, end_date=end_date)
        
        if df.empty:
            raise ValueError(f"获取{symbol}数据失败，返回空数据")
        
        # 检查数据格式
        print(f"\n获取 {symbol} 数据成功:")
        print(f"  数据量: {len(df)}")
        print(f"  时间范围: {df['日期'].min()} ~ {df['日期'].max()}")
        print(f"  价格范围: {df['收盘'].min():.2f} ~ {df['收盘'].max():.2f}")
        
        # 转换为标准格式
        df_standard = df.copy()
        df_standard['date'] = df_standard['日期']
        df_standard['open'] = df_standard['开盘']
        df_standard['high'] = df_standard['最高']
        df_standard['low'] = df_standard['最低']
        df_standard['close'] = df_standard['收盘']
        df_standard['volume'] = df_standard['成交量']
        
        # 保留需要的列
        df_standard = df_standard[['date', 'open', 'high', 'low', 'close', 'volume']]
        
        return df_standard
    
    except Exception as e:
        print(f"获取{symbol}数据出错: {e}")
        return None

def verify_data_quality(df, symbol):
    """验证数据质量"""
    print(f"\n=== 验证 {symbol} 数据质量 ===")
    
    # 1. 检查时间连续性
    df_sorted = df.sort_values('date')
    df_sorted['date'] = pd.to_datetime(df_sorted['date'])
    date_diff = df_sorted['date'].diff().dt.days.dropna()
    
    print(f"数据量: {len(df)}")
    print(f"时间范围: {df_sorted['date'].min().date()} ~ {df_sorted['date'].max().date()}")
    print(f"时间连续性: 平均间隔 {date_diff.mean():.2f} 天，最大间隔 {date_diff.max()} 天")
    
    # 2. 检查价格合理性
    print(f"价格范围: {df['close'].min():.2f} ~ {df['close'].max():.2f}")
    print(f"平均价格: {df['close'].mean():.2f}")
    
    # 3. 检查异常值
    price_std = df['close'].std()
    price_mean = df['close'].mean()
    outliers = df[(df['close'] > price_mean + 3*price_std) | (df['close'] < price_mean - 3*price_std)]
    print(f"价格异常值数量: {len(outliers)} (3倍标准差外)")
    
    # 4. 随机抽样
    np.random.seed(42)
    sample_size = min(10, len(df))
    sample_indices = np.random.choice(len(df), sample_size, replace=False)
    sample_dates = df_sorted.iloc[sample_indices]['date'].dt.strftime('%Y-%m-%d').tolist()
    sample_prices = df_sorted.iloc[sample_indices]['close'].round(2).tolist()
    
    print(f"\n随机抽样 {sample_size} 天数据:")
    for i, (date_str, price) in enumerate(zip(sample_dates, sample_prices), 1):
        print(f"  {i}. {date_str}: {price}")
    
    return True

def main():
    print("开始检查和修复期货数据时间格式...")
    
    # 1. 检查现有数据
    check_results = check_futures_data_quality()
    
    # 2. 重点检查RB数据
    print("\n\n=== 重点检查RB数据 ===")
    rb_file = Path('futures/continuous/RB_main.parquet')
    
    if rb_file.exists():
        rb_data = pd.read_parquet(rb_file)
        print(f"现有RB数据量: {len(rb_data)}")
        print(f"列名: {rb_data.columns.tolist()}")
        
        if 'date' in rb_data.columns:
            print(f"时间列'datetime'数据类型: {rb_data['date'].dtype}")
            print(f"前5个时间值: {rb_data['date'].head(5).tolist()}")
            print(f"后5个时间值: {rb_data['date'].tail(5).tolist()}")
    else:
        print("RB数据文件不存在")
    
    # 3. 测试获取真实数据
    print("\n\n=== 测试获取真实RB数据 ===")
    real_rb_data = get_real_futures_data('RB', start_date='20220101', end_date='20221231')
    
    if real_rb_data is not None:
        # 验证数据
        verify_data_quality(real_rb_data, 'RB')
        
        # 保存测试
        test_path = Path('test_real_rb.parquet')
        real_rb_data.to_parquet(test_path)
        print(f"\n真实RB测试数据已保存到: {test_path}")
    
    print("\n检查完成！")

if __name__ == "__main__":
    main()