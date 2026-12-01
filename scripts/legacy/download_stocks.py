"""
从新浪、腾讯等平台下载股票真实日K数据
使用AKShare - 国内免费金融数据接口
"""
import os
import pandas as pd
import akshare as ak
from datetime import datetime

# 股票列表 - A股常用股票（新浪代码格式）
STOCKS_A = [
    ("sh600519", "茅台"),
    ("sz000001", "平安银行"),
    ("sh600036", "招商银行"),
    ("sz000858", "五粮液"),
    ("sz300750", "宁德时代"),
    ("sz002594", "比亚迪"),
    ("sz000661", "长春高新"),
    ("sh600900", "长江电力"),
    ("sh601318", "中国平安"),
    ("sz000333", "美的集团"),
    ("sz000651", "格力电器"),
    ("sh600276", "恒瑞医药"),
    ("sh601888", "中国中免"),
    ("sz300896", "CardFactory"),
    ("sz002475", "立讯精密"),
    ("sh600030", "中信证券"),
    ("sh601012", "隆基绿能"),
    ("sh600089", "特变电工"),
    ("sz000725", "京东方A"),
    ("sh601166", "兴业银行"),
    ("sh600016", "民生银行"),
    ("sh600000", "浦发银行"),
    ("sh601398", "工商银行"),
    ("sh601939", "建设银行"),
    ("sh601288", "农业银行"),
    ("sh601988", "中国银行"),
    ("sh601328", "交通银行"),
    ("sz000002", "万科A"),
    ("sh600048", "保利发展"),
    ("sh600587", "新华医疗"),
    ("sz000417", "河北建投"),
    ("sh600664", "哈药股份"),
    ("sh600060", "海信视像"),
    ("sz000513", "丽珠集团"),
    ("sh600055", "万东医疗"),
    ("sz000403", "派林生物"),
    ("sh600529", "山东药玻"),
    ("sh603259", "药明康德"),
    ("sz300759", "惠伦高科"),
    ("sh600745", "闻泰科技"),
    ("sz000100", "TCL科技"),
    ("sh600703", "三安光电"),
    ("sz002230", "科大讯飞"),
    ("sz002410", "广联达"),
    ("sz300015", "爱尔眼科"),
    ("sz300059", "东方财富"),
    ("sh600050", "中国联通"),
    ("sh600030", "中信证券"),
    ("sh600016", "民生银行"),
    ("sh600000", "浦发银行"),
    ("sh601166", "兴业银行"),
    ("sh601818", "光大银行"),
    ("sh600015", "华夏银行"),
    ("sh600036", "招商银行"),
    ("sh601328", "交通银行"),
    ("sh601998", "中信银行"),
    ("sh600816", "中国中车"),
    ("sh600028", "中国石化"),
    ("sh600026", "中远海运"),
    ("sh600019", "宝钢股份"),
    ("sh600017", "日照港"),
    ("sh600010", "包钢股份"),
    ("sh600009", "上海机场"),
    ("sh600006", "东风汽车"),
    ("sh600005", "武钢股份"),
    ("sh600004", "白云机场"),
    ("sh600003", "ST东北高"),
    ("sh600002", "齐鲁石化"),
    ("sh601857", "中国石油"),
    ("sh601088", "上海港"),
    ("sh601866", "中远海控"),
    ("sh601919", "中远海特"),
    ("sh601872", "招商轮船"),
    ("sh601859", "贵州燃气"),
    ("sh601828", "美达股份"),
    ("sh601801", "皖新传媒"),
    ("sh601799", "星宇股份"),
    ("sh601789", "宁波建工"),
    ("sh601766", "中国中车"),
    ("sh601618", "中国中冶"),
    ("sh601601", "中国太保"),
    ("sh601555", "东华科技"),
    ("sh601518", "吉林高速"),
    ("sh601390", "中国中铁"),
    ("sh601333", "新华保险"),
    ("sh601298", "山东高速"),
    ("sh601211", "国泰君安"),
    ("sh601088", "上海港"),
    ("sh600029", "南方航空"),
    ("sh600028", "中国石化"),
    ("sh600027", "华映科技"),
    ("sh600023", "浙能电力"),
    ("sh600018", "上港集团"),
    ("sh600016", "民生银行"),
    ("sh600015", "华夏银行"),
    ("sh600011", "江苏国泰"),
    ("sh600010", "包钢股份"),
    ("sh600009", "上海机场"),
    ("sh600008", "首创股份"),
    ("sh600007", "中国国贸"),
    ("sh600006", "东风汽车"),
]

# 港股列表（腾讯代码格式）
STOCKS_HK = [
    ("hk00700", "腾讯控股"),
    ("hk09988", "阿里巴巴"),
    ("hk00941", "中国移动"),
    ("hk00005", "汇丰控股"),
    ("hk00388", "港交所"),
    ("hk01211", "比亚迪股份"),
    ("hk03690", "美团"),
    ("hk09626", "京东健康"),
    ("hk02318", "中国平安"),
    ("hk0185", "吉利汽车"),
]

OUTPUT_DIR = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\stock"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def download_akshare(symbol, name):
    """使用AKShare下载A股数据"""
    try:
        print(f"正在下载 {symbol} ({name})...")
        
        # 判断市场
        if symbol.startswith('sh'):
            df = ak.stock_zh_a_hist(symbol=symbol.replace('sh', ''), period="daily", start_date="20100101", end_date="20261231", adjust="qfq")
        elif symbol.startswith('sz'):
            df = ak.stock_zh_a_hist(symbol=symbol.replace('sz', ''), period="daily", start_date="20100101", end_date="20261231", adjust="qfq")
        
        if df is None or df.empty:
            print(f"  ❌ 无数据: {symbol}")
            return False, None
        
        # 简化列名
        df.columns = ['Date', 'Open', 'Close', 'High', 'Low', 'Volume', 'Amount', 'Amplitude', 'Change_pct', 'Change', 'Turnover']
        df = df[['Date', 'Open', 'High', 'Low', 'Close', 'Volume']]
        
        # 保存
        filename = f"{symbol}.parquet"
        filepath = os.path.join(OUTPUT_DIR, filename)
        df.to_parquet(filepath, index=False)
        print(f"  ✅ 保存: {filename} ({len(df)}条)")
        return True, len(df)
        
    except Exception as e:
        print(f"  ❌ 失败 {symbol}: {str(e)[:80]}")
        return False, str(e)[:50]

def download_hk_stock(symbol, name):
    """使用AKShare下载港股数据"""
    try:
        print(f"正在下载 {symbol} ({name})...")
        
        # 港股代码处理
        hk_code = symbol.replace('hk', '')
        df = ak.stock_hk_hist(symbol=hk_code, period="daily", start_date="20100101", end_date="20261231")
        
        if df is None or df.empty:
            print(f"  ❌ 无数据: {symbol}")
            return False, None
        
        # 简化列名
        df.columns = ['Date', 'Open', 'Close', 'High', 'Low', 'Volume', 'Amount', 'Change_pct']
        df = df[['Date', 'Open', 'High', 'Low', 'Close', 'Volume']]
        
        # 保存
        filename = f"{symbol}.parquet"
        filepath = os.path.join(OUTPUT_DIR, filename)
        df.to_parquet(filepath, index=False)
        print(f"  ✅ 保存: {filename} ({len(df)}条)")
        return True, len(df)
        
    except Exception as e:
        print(f"  ❌ 失败 {symbol}: {str(e)[:80]}")
        return False, str(e)[:50]

# 下载所有股票数据
print("=" * 60)
print("开始从新浪/腾讯下载股票真实数据...")
print("=" * 60)

results = []

print("\n[1/2] 下载A股数据...")
a_success = 0
for symbol, name in STOCKS_A:
    success, info = download_akshare(symbol, name)
    results.append((symbol, name, success, info))
    if success:
        a_success += 1

print("\n[2/2] 下载港股数据...")
hk_success = 0
for symbol, name in STOCKS_HK:
    success, info = download_hk_stock(symbol, name)
    results.append((symbol, name, success, info))
    if success:
        hk_success += 1

# 汇总结果
print("\n" + "=" * 60)
print("下载完成!")
print("=" * 60)
print(f"A股: 成功 {a_success}/{len(STOCKS_A)}")
print(f"港股: 成功 {hk_success}/{len(STOCKS_HK)}")
print(f"总计: 成功 {a_success + hk_success}/{len(STOCKS_A) + len(STOCKS_HK)}")

# 保存结果
result_df = pd.DataFrame(results, columns=['股票代码', '名称', '状态', '数据量/错误信息'])
result_df.to_csv(r"C:\Users\强\.openakita\workspaces\default\data\cta_research\download_results.csv", index=False, encoding='utf-8-sig')
print(f"\n结果已保存到 download_results.csv")
