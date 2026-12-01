import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

class DataQualityChecker:
    def __init__(self, base_path):
        self.base_path = base_path
        self.issues = []
        
    def check_file_exists(self, file_path, description):
        """检查文件是否存在"""
        if os.path.exists(file_path):
            print(f"✓ {description}: 文件存在")
            return True
        else:
            issue = f"{description}: 文件不存在 - {file_path}"
            self.issues.append(issue)
            print(f"✗ {issue}")
            return False
    
    def check_parquet_file(self, file_path, description):
        """检查parquet文件质量"""
        if not self.check_file_exists(file_path, description):
            return
        
        try:
            df = pd.read_parquet(file_path)
            print(f"  - 数据形状: {df.shape[0]} 行 × {df.shape[1]} 列")
            
            # 检查缺失值
            missing_counts = df.isnull().sum()
            missing_cols = missing_counts[missing_counts > 0]
            if len(missing_cols) > 0:
                issue = f"{description}: 有缺失值的列 - {', '.join(missing_cols.index.tolist())}"
                self.issues.append(issue)
                print(f"  ✗ {issue}")
            
            # 检查重复行
            duplicates = df.duplicated().sum()
            if duplicates > 0:
                issue = f"{description}: 有 {duplicates} 条重复行"
                self.issues.append(issue)
                print(f"  ✗ {issue}")
            
            # 检查日期列（如果有）
            date_cols = [col for col in df.columns if 'date' in col.lower() or 'time' in col.lower()]
            for col in date_cols:
                if pd.api.types.is_datetime64_any_dtype(df[col].dtype):
                    min_date = df[col].min()
                    max_date = df[col].max()
                    print(f"  - {col}: {min_date} 到 {max_date}")
            
        except Exception as e:
            issue = f"{description}: 读取失败 - {str(e)}"
            self.issues.append(issue)
            print(f"  ✗ {issue}")
    
    def check_data_directories(self):
        """检查数据目录结构"""
        data_dirs = [
            "futures/daily",
            "futures/basic",
            "futures/basis",
            "futures/continuous",
            "futures/main_contract",
            "futures/position_rank",
            "calendar",
            "macro",
            "mappings"
        ]
        
        for dir_path in data_dirs:
            full_path = os.path.join(self.base_path, dir_path)
            if os.path.exists(full_path):
                files = os.listdir(full_path)
                file_count = len(files)
                parquet_count = len([f for f in files if f.endswith('.parquet')])
                if file_count > 0:
                    print(f"✓ {dir_path}: {file_count} 个文件 ({parquet_count} 个parquet文件)")
                    if file_count > 0 and parquet_count == 0:
                        issue = f"{dir_path}: 有文件但无parquet格式数据"
                        self.issues.append(issue)
                else:
                    issue = f"{dir_path}: 目录为空"
                    self.issues.append(issue)
                    print(f"✗ {issue}")
            else:
                issue = f"{dir_path}: 目录不存在"
                self.issues.append(issue)
                print(f"✗ {issue}")
    
    def check_summary_data(self):
        """检查数据统计摘要"""
        summary_path = os.path.join(self.base_path, "data_summary.parquet")
        self.check_parquet_file(summary_path, "数据统计摘要")
    
    def check_database(self):
        """检查数据库状态"""
        db_check_path = os.path.join(self.base_path, "scripts", "check_db.py")
        if self.check_file_exists(db_check_path, "数据库检查脚本"):
            try:
                print("运行数据库检查...")
                os.system(f'cd "{self.base_path}" && python scripts/check_db.py')
            except Exception as e:
                issue = f"数据库检查失败: {str(e)}"
                self.issues.append(issue)
                print(f"✗ {issue}")
    
    def check_script_completeness(self):
        """检查脚本完整性"""
        scripts = [
            "download_main.py",
            "download_main_v2.py",
            "update_daily.py",
            "update_main_contract.py",
            "update_basis.py",
            "generate_main_continuous.py",
            "generate_main_contract_map.py"
        ]
        
        for script in scripts:
            script_path = os.path.join(self.base_path, "scripts", script)
            self.check_file_exists(script_path, f"脚本 {script}")
    
    def run_checks(self):
        """运行所有检查"""
        print("=" * 60)
        print("数据质量检查开始")
        print("=" * 60)
        
        # 检查核心文件
        print("\n1. 核心文件检查:")
        self.check_summary_data()
        
        # 检查数据目录
        print("\n2. 数据目录检查:")
        self.check_data_directories()
        
        # 检查脚本完整性
        print("\n3. 脚本完整性检查:")
        self.check_script_completeness()
        
        # 检查数据库
        print("\n4. 数据库状态检查:")
        self.check_database()
        
        # 生成报告
        print("\n" + "=" * 60)
        print("检查完成")
        print("=" * 60)
        
        if self.issues:
            print(f"发现 {len(self.issues)} 个问题:")
            for i, issue in enumerate(self.issues, 1):
                print(f"  {i}. {issue}")
            
            # 保存日志
            log_dir = os.path.join(self.base_path, "logs")
            os.makedirs(log_dir, exist_ok=True)
            log_file = os.path.join(log_dir, f"data_check_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
            
            with open(log_file, 'w', encoding='utf-8') as f:
                f.write(f"数据检查报告 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("=" * 60 + "\n")
                f.write(f"发现问题数量: {len(self.issues)}\n")
                for issue in self.issues:
                    f.write(f"- {issue}\n")
                f.write("=" * 60 + "\n")
            
            print(f"\n详细报告已保存到: {log_file}")
            return False
        else:
            print("✓ 所有检查通过，未发现问题")
            return True

def main():
    # 设置基础路径
    base_path = r"C:\Users\强\.openakita\workspaces\default\data\cta_research"
    
    # 创建检查器并运行
    checker = DataQualityChecker(base_path)
    success = checker.run_checks()
    
    # 返回检查结果
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = main()
    exit(exit_code)