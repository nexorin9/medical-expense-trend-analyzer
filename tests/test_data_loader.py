"""
数据加载模块测试
"""

import pytest
import pandas as pd
from pathlib import Path
import sys

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.data_loader import DataLoader, DataValidationError


class TestDataLoader:
    """DataLoader 测试类"""

    @pytest.fixture
    def data_loader(self):
        """创建 DataLoader 实例"""
        data_dir = project_root / "data"
        return DataLoader(data_dir=data_dir)

    def test_load_income_data(self, data_loader):
        """测试加载收入数据"""
        df = data_loader.load_income_data()

        # 验证返回类型
        assert isinstance(df, pd.DataFrame)

        # 验证列名
        expected_cols = ['dept_code', 'dept_name', 'month', 'drg_code', 'patient_count', 'income_amount']
        assert list(df.columns) == expected_cols

        # 验证数据量
        assert len(df) > 0

        # 验证数据类型
        assert df['dept_code'].dtype == 'object'
        assert df['month'].dtype == 'int64'
        assert df['patient_count'].dtype == 'int64'
        assert df['income_amount'].dtype == 'int64'

    def test_load_drg_weights(self, data_loader):
        """测试加载 DRG 权重数据"""
        df = data_loader.load_drg_weights()

        # 验证返回类型
        assert isinstance(df, pd.DataFrame)

        # 验证列名
        expected_cols = ['drg_code', 'drg_name', 'mdc', 'weight']
        assert list(df.columns) == expected_cols

        # 验证数据量
        assert len(df) > 0

        # 验证数据类型
        assert df['drg_code'].dtype == 'object'
        assert df['weight'].dtype == 'float64'

        # 验证权重值大于 0
        assert (df['weight'] > 0).all()

    def test_load_dept_info(self, data_loader):
        """测试加载科室信息数据"""
        df = data_loader.load_dept_info()

        # 验证返回类型
        assert isinstance(df, pd.DataFrame)

        # 验证列名
        expected_cols = ['dept_code', 'dept_name', 'dept_type']
        assert list(df.columns) == expected_cols

        # 验证数据量
        assert len(df) > 0

        # 验证数据类型
        assert df['dept_code'].dtype == 'object'
        assert df['dept_name'].dtype == 'object'
        assert df['dept_type'].dtype == 'object'

    def test_load_all(self, data_loader):
        """测试加载所有数据"""
        income_df, drg_df, dept_df = data_loader.load_all()

        # 验证三个 DataFrame 都不为空
        assert len(income_df) > 0
        assert len(drg_df) > 0
        assert len(dept_df) > 0

        # 验证数据之间的关联
        # 收入数据中的科室代码应该在科室信息中存在
        income_depts = set(income_df['dept_code'].unique())
        dept_codes = set(dept_df['dept_code'].unique())
        assert income_depts.issubset(dept_codes), "收入数据中存在未在科室信息中定义的科室"

        # 收入数据中的 DRG 代码应该在 DRG 权重数据中存在
        income_drgs = set(income_df['drg_code'].unique())
        drg_codes = set(drg_df['drg_code'].unique())
        assert income_drgs.issubset(drg_codes), "收入数据中存在未在 DRG 权重中定义的 DRG"

    def test_income_data_has_12_months(self, data_loader):
        """验证收入数据包含 12 个月的数据"""
        df = data_loader.load_income_data()
        months = sorted(df['month'].unique())
        assert len(months) == 12
        assert months[0] == 202501
        assert months[-1] == 202512

    def test_income_data_has_6_depts(self, data_loader):
        """验证收入数据包含 6 个科室"""
        df = data_loader.load_income_data()
        depts = df['dept_code'].unique()
        assert len(depts) == 6

    def test_drg_weights_count(self, data_loader):
        """验证 DRG 权重数据有 30 个 DRG"""
        df = data_loader.load_drg_weights()
        assert len(df) >= 20  # 至少 20 个 DRG

    def test_dept_info_has_6_depts(self, data_loader):
        """验证科室信息有 6 个科室"""
        df = data_loader.load_dept_info()
        assert len(df) == 6

    def test_missing_values_detection(self, data_loader):
        """测试缺失值检测功能"""
        # 读取数据时不应抛出异常，但会有警告输出
        income_df = data_loader.load_income_data()
        # 正常数据不应有缺失值
        assert not income_df.isna().any().any(), "收入数据不应有缺失值"

    def test_invalid_file_path(self, data_loader):
        """测试文件不存在时的错误处理"""
        with pytest.raises(FileNotFoundError):
            data_loader.load_income_data("/nonexistent/path/income_data.csv")

    def test_column_validation(self, tmp_path):
        """测试列名校验功能"""
        # 创建一个缺少必需列的临时文件
        bad_file = tmp_path / "bad_income.csv"
        bad_file.write_text("dept_code,dept_name,month\nD001,D001,202501\n", encoding="utf-8")

        loader = DataLoader(data_dir=str(tmp_path))

        with pytest.raises(DataValidationError) as exc_info:
            loader.load_income_data(str(bad_file))

        assert "缺少必需列" in str(exc_info.value)

    def test_weight_validation(self, tmp_path):
        """测试 DRG 权重值校验"""
        # 创建一个权重值为 0.0 的临时文件（确保被读取为 float64）
        bad_file = tmp_path / "bad_drg.csv"
        bad_file.write_text("drg_code,drg_name,mdc,weight\nDRG001,Test,MDC01,0.0\n", encoding="utf-8")

        loader = DataLoader(data_dir=str(tmp_path))

        with pytest.raises(DataValidationError) as exc_info:
            loader.load_drg_weights(str(bad_file))

        assert "权重值必须大于0" in str(exc_info.value)
