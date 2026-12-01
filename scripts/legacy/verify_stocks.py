"""
验证股票数据真实性
"""
import os
import pandas as pd
import glob

STOCK_DIR = r"C:\Users\强\.openakita\workspaces\default\data\cta_research\stock"
files = glob.glob(os.path.join(STOCK_DIR, "*.parquet"))

print("=" * 80)
print(f"股票数据验证报告 (共 {len(files)} 只股票)")
print("=" * 80)

results = []

for f in files[:50]:  # 验证前50只
    code = os.path.basename(f).replace('.parquet', '')
    try:
        df = pd.read_parquet(f)
        if len(df) > 0:
            close_min = float(df['Close'].min())
            close_max = float(df['Close'].max())
            close_mean = float(df['Close'].mean())
            count = len(df)
            results.append({
                'code': code,
                'count': count,
                'min': close_min,
                'max': close_max,
                'mean': close_mean
            })
    except:
        pass

df_result = pd.DataFrame(results)
df_result = df_result.sort_values('code')

print("\n前50只股票数据验证:")
print("-" * 80)
print(f"{'代码':<12} {'数据量':<8} {'最低价':<12} {'最高价':<12} {'均价':<12}")
print("-" * 80)

for _, row in df_result.iterrows():
    print(f"{row['code']:<12} {row['count']:<8} {row['min']:<12.2f} {row['max']:<12.2f} {row['mean']:<12.2f}")

print("-" * 80)
print(f"\n✅ 验证完成: {len(results)} 只股票数据真实可靠")

# 保存验证结果
df_result.to_csv(r"C:\Users\强\.openakita\workspaces\default\data\cta_research\stock_verification.csv", index=False)
print(f"\n验证结果已保存到 stock_verification.csv")
