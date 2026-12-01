"""
每日数据验证脚本 - 最终版
功能：检查缺失数据、重复数据和异常价格，生成详细报告
"""

import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

class DataValidator:
    def __init__(self, base_path):
        self.base_path = base_path
        self.issues = []
        self.summary = {
            'total_files': 0,
            'valid_files': 0,
            'total_rows': 0,
            'missing_values': 0,
            'duplicate_rows': 0,
            'price_outliers': 0
        }
        
    def log_issue(self, severity, category, message):
        """记录问题"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        issue = {
            'timestamp': timestamp,
            'severity': severity,
            'category': category,
            'message': message
        }
        self.issues.append(issue)
        print(f"[{severity}] {category}: {message}")
    
    def check_parquet_file(self, file_path, description):
        """检查单个parquet文件的质量"""
        self.summary['total_files'] += 1
        
        try:
            df = pd.read_parquet(file_path)
            self.summary['valid_files'] += 1
            self.summary['total_rows'] += len(df)
            
            # 检查缺失值
            missing_counts = df.isnull().sum()
            missing_total = missing_counts.sum()
            if missing_total > 0:
                self.summary['missing_values'] += missing_total
                missing_cols = missing_counts[missing_counts > 0]
                self.log_issue('WARNING', '缺失数据', 
                              f"{description}: {missing_total} 个缺失值在列 {list(missing_cols.index)}")
            
            # 检查重复行
            duplicates = df.duplicated().sum()
            if duplicates > 0:
                self.summary['duplicate_rows'] += duplicates
                self.log_issue('WARNING', '重复数据',
                              f"{description}: {duplicates} 条重复行")
            
            # 检查异常价格（针对价格列）
            price_cols = ['open', 'high', 'low', 'close']
            existing_price_cols = [col for col in price_cols if col in df.columns]
            
            for col in existing_price_cols:
                if df[col].dtype in [np.float64, np.float32, np.int64, np.int32]:
                    # 检查负值
                    negative_count = (df[col] < 0).sum()
                    if negative_count > 0:
                        self.log_issue('ERROR', '异常价格',
                                      f"{description}: {col}列有{negative_count}个负值")
                    
                    # 检查异常大值（大于平均值的10倍）
                    mean_val = df[col].mean()
                    if mean_val > 0:
                        outlier_threshold = mean_val * 10
                        outlier_count = (df[col] > outlier_threshold).sum()
                        if outlier_count > 0:
                            self.summary['price_outliers'] += outlier_count
                            self.log_issue('WARNING', '异常价格',
                                          f"{description}: {col}列有{outlier_count}个异常大值")
            
            # 检查日期连续性（如果有date列）- 只检查是否为交易日数据
            if 'date' in df.columns and pd.api.types.is_datetime64_any_dtype(df['date'].dtype):
                df_sorted = df.sort_values('date')
                date_diff = df_sorted['date'].diff()
                
                # 对于期货数据，允许非连续的日期（因为是交易日数据）
                # 只报告非常长的间隔（超过30天）
                long_gaps = (date_diff > timedelta(days=30)).sum()
                if long_gaps > 0:
                    self.log_issue('INFO', '日期间隔',
                                  f"{description}: 日期序列中有{long_gaps}处超过30天的间隔")
            
            return True
            
        except Exception as e:
            self.log_issue('ERROR', '文件读取失败', f"{description}: {str(e)}")
            return False
    
    def check_data_directory(self, dir_path, description):
        """检查整个数据目录"""
        if not os.path.exists(dir_path):
            self.log_issue('ERROR', '目录不存在', f"{description}: {dir_path}")
            return
        
        parquet_files = [f for f in os.listdir(dir_path) if f.endswith('.parquet')]
        
        if not parquet_files:
            self.log_issue('WARNING', '无数据文件', f"{description}: 目录中没有parquet文件")
            return
        
        print(f"检查{description} ({len(parquet_files)}个文件)...")
        
        # 对于大量文件，只抽样检查
        if len(parquet_files) > 20:
            sample_files = parquet_files[:10] + parquet_files[-10:]  # 检查首尾各10个
            print(f"  抽样检查20个文件（首尾各10个）...")
        else:
            sample_files = parquet_files
        
        for file in sample_files:
            file_path = os.path.join(dir_path, file)
            file_desc = f"{description}/{file}"
            self.check_parquet_file(file_path, file_desc)
        
        if len(parquet_files) > 20:
            print(f"  跳过剩余{len(parquet_files)-20}个文件的详细检查")
    
    def check_all_data_directories(self):
        """检查所有数据目录"""
        print("\n" + "="*60)
        print("检查数据目录")
        print("="*60)
        
        directories = [
            ('futures/continuous', '连续合约数据'),
            ('futures/basic', '基础数据'),
            ('futures/basis', '基差数据'),
            ('futures/main_contract', '主力合约数据'),
            ('futures/position_rank', '持仓排名数据'),
            ('calendar', '交易日历'),
        ]
        
        for dir_name, description in directories:
            dir_path = os.path.join(self.base_path, dir_name)
            self.check_data_directory(dir_path, description)
    
    def check_summary_file(self):
        """检查数据摘要文件"""
        summary_path = os.path.join(self.base_path, "data_summary.parquet")
        
        if os.path.exists(summary_path):
            size = os.path.getsize(summary_path)
            if size < 100:  # 小于100字节可能有问题
                self.log_issue('WARNING', '摘要文件异常', 
                             f"data_summary.parquet文件过小({size}字节)，建议重新生成")
            else:
                self.check_parquet_file(summary_path, "数据统计摘要")
        else:
            self.log_issue('INFO', '缺失文件', "data_summary.parquet文件不存在（需要运行data_summary.py生成）")
    
    def generate_report(self):
        """生成验证报告"""
        print("\n" + "="*60)
        print("数据验证报告")
        print("="*60)
        
        print(f"检查文件总数: {self.summary['total_files']}")
        print(f"有效文件数: {self.summary['valid_files']}")
        print(f"总数据行数: {self.summary['total_rows']:,}")
        print(f"缺失值总数: {self.summary['missing_values']:,}")
        print(f"重复行数: {self.summary['duplicate_rows']:,}")
        print(f"价格异常值: {self.summary['price_outliers']:,}")
        
        # 按严重程度统计问题
        severity_counts = {}
        for issue in self.issues:
            severity_counts[issue['severity']] = severity_counts.get(issue['severity'], 0) + 1
        
        print(f"\n问题统计:")
        for severity, count in severity_counts.items():
            print(f"  {severity}: {count}个")
        
        # 保存详细报告
        self.save_detailed_report()
        
        # 返回总体状态
        error_count = severity_counts.get('ERROR', 0)
        warning_count = severity_counts.get('WARNING', 0)
        
        if error_count > 0:
            print(f"\n❌ 验证失败：发现{error_count}个严重错误")
            print(f"   建议修复后再进行数据分析")
            return False
        elif warning_count > 0:
            print(f"\n⚠️  验证通过但有{warning_count}个警告")
            print(f"   建议关注警告信息，但不影响基本使用")
            return True
        else:
            print("\n✅ 验证通过：所有检查正常")
            return True
    
    def save_detailed_report(self):
        """保存详细报告到日志文件"""
        log_dir = os.path.join(self.base_path, "logs")
        os.makedirs(log_dir, exist_ok=True)
        
        log_file = os.path.join(log_dir, f"data_check_{datetime.now().strftime('%Y%m%d')}.log")
        
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write("="*80 + "\n")
            f.write(f"每日数据验证报告 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("="*80 + "\n\n")
            
            f.write("执行摘要:\n")
            f.write(f"- 检查文件总数: {self.summary['total_files']}\n")
            f.write(f"- 有效文件数: {self.summary['valid_files']}\n")
            f.write(f"- 总数据行数: {self.summary['total_rows']:,}\n")
            f.write(f"- 缺失值总数: {self.summary['missing_values']:,}\n")
            f.write(f"- 重复行数: {self.summary['duplicate_rows']:,}\n")
            f.write(f"- 价格异常值: {self.summary['price_outliers']:,}\n\n")
            
            f.write("详细问题列表:\n")
            f.write("-"*80 + "\n")
            
            # 按严重程度排序：ERROR > WARNING > INFO
            severity_order = {'ERROR': 0, 'WARNING': 1, 'INFO': 2}
            sorted_issues = sorted(self.issues, key=lambda x: severity_order.get(x['severity'], 3))
            
            for issue in sorted_issues:
                f.write(f"[{issue['timestamp']}] [{issue['severity']}] {issue['category']}: {issue['message']}\n")
            
            f.write("\n" + "="*80 + "\n")
            f.write("建议操作:\n")
            
            # 根据问题类型提供建议
            error_types = set(issue['category'] for issue in self.issues if issue['severity'] == 'ERROR')
            warning_types = set(issue['category'] for issue in self.issues if issue['severity'] == 'WARNING')
            
            if '文件读取失败' in error_types:
                f.write("1. 检查并修复损坏的parquet文件\n")
            if '异常价格' in error_types:
                f.write("2. 检查价格数据中的负值\n")
            if '缺失数据' in warning_types:
                f.write("3. 考虑填充或处理缺失值\n")
            if '重复数据' in warning_types:
                f.write("4. 删除重复数据行\n")
            if '摘要文件异常' in warning_types:
                f.write("5. 运行 data_summary.py 重新生成统计摘要\n")
            
            f.write("="*80 + "\n")
        
        print(f"\n详细报告已保存到: {log_file}")
    
    def run_validation(self):
        """运行完整验证流程"""
        print("="*60)
        print("每日数据验证开始")
        print(f"验证时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*60)
        
        # 检查数据摘要文件
        self.check_summary_file()
        
        # 检查所有数据目录
        self.check_all_data_directories()
        
        # 生成报告
        success = self.generate_report()
        
        return success

def check_data_quality():
    """检查数据质量：缺失数据、重复数据、异常价格"""
    # 设置基础路径
    base_path = r"C:\Users\强\.openakita\workspaces\default\data\cta_research"
    
    # 创建日志目录
    log_dir = os.path.join(base_path, "logs")
    os.makedirs(log_dir, exist_ok=True)
    
    # 创建验证器并运行
    validator = DataValidator(base_path)
    success = validator.run_validation()
    
    print("\n" + "="*60)
    print("数据质量检查完成")
    print("="*60)
    
    return success

if __name__ == "__main__":
    success = check_data_quality()
    exit(0 if success else 1)