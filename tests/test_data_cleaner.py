"""
数据清洗与合并模块测试
"""

import pytest
import pandas as pd
import numpy as np
from src.data_cleaner import DataCleaner, DataCleanerError


class TestDataCleaner:
    """DataCleaner 测试类"""

    @pytest.fixture
    def sample_income_data(self):
        """示例收入数据"""
        return pd.DataFrame({
            'dept_code': ['D001', 'D001', 'D002', 'D002'],
            'dept_name': ['心内科', '心内科', '神经内科', '神经内科'],
            'month': [202501, 202502, 202501, 202502],
            'drg_code': ['DRG001', 'DRG001', 'DRG002', 'DRG002'],
            'patient_count': [10, 12, 8, 10],
            'income_amount': [152000, 182400, 96800, 121000]
        })

    @pytest.fixture
    def sample_drg_weights(self):
        """示例 DRG 权重数据"""
        return pd.DataFrame({
            'drg_code': ['DRG001', 'DRG002'],
            'drg_name': ['急性心肌梗死伴并发症', '急性心肌梗死不伴并发症'],
            'mdc': ['MDC05', 'MDC05'],
            'weight': [1.52, 1.21]
        })

    @pytest.fixture
    def sample_dept_info(self):
        """示例科室信息数据"""
        return pd.DataFrame({
            'dept_code': ['D001', 'D002'],
            'dept_name': ['心内科', '神经内科'],
            'dept_type': ['内科', '内科']
        })

    @pytest.fixture
    def cleaner(self):
        """DataCleaner 实例"""
        return DataCleaner()

    def test_clean_income_data_normal(self, cleaner, sample_income_data):
        """测试正常数据清洗"""
        result = cleaner.clean_income_data(sample_income_data)

        assert 'is_anomaly' in result.columns
        assert result['is_anomaly'].isna().all()
        assert result['income_amount'].dtype in [np.int64, np.float64]
        assert result['patient_count'].dtype in [np.int64, np.float64]

    def test_clean_income_data_with_anomalies(self, cleaner):
        """测试异常值标记"""
        data = pd.DataFrame({
            'dept_code': ['D001', 'D001', 'D001'],
            'dept_name': ['心内科', '心内科', '心内科'],
            'month': [202501, 202501, 202501],
            'drg_code': ['DRG001', 'DRG001', 'DRG001'],
            'patient_count': [10, 0, -5],
            'income_amount': [152000, 0, -1000]
        })

        result = cleaner.clean_income_data(data)

        # 检查异常标记
        assert result.loc[0, 'is_anomaly'] is None  # 正常数据
        assert '零人次' in result.loc[1, 'is_anomaly']
        assert '负人次' in result.loc[2, 'is_anomaly']
        assert '负收入' in result.loc[2, 'is_anomaly']

    def test_clean_income_data_empty(self, cleaner):
        """测试空数据抛出异常"""
        with pytest.raises(DataCleanerError):
            cleaner.clean_income_data(pd.DataFrame())

    def test_merge_data_success(self, cleaner, sample_income_data, sample_drg_weights, sample_dept_info):
        """测试成功合并数据"""
        # 先清洗数据
        cleaned_income = cleaner.clean_income_data(sample_income_data)
        result = cleaner.merge_data(cleaned_income, sample_drg_weights, sample_dept_info)

        # 检查合并后的列
        expected_cols = ['dept_code', 'dept_name', 'month', 'drg_code',
                        'patient_count', 'income_amount', 'drg_name', 'mdc',
                        'weight', 'dept_type', 'unit_weighted_income', 'is_anomaly']
        for col in expected_cols:
            assert col in result.columns

        # 检查数据行数
        assert len(result) == len(sample_income_data)

        # 检查权重匹配
        assert result.loc[0, 'drg_name'] == '急性心肌梗死伴并发症'
        assert result.loc[0, 'weight'] == 1.52

    def test_merge_data_empty_income(self, cleaner, sample_drg_weights, sample_dept_info):
        """测试空收入数据抛出异常"""
        with pytest.raises(DataCleanerError):
            cleaner.merge_data(pd.DataFrame(), sample_drg_weights, sample_dept_info)

    def test_merge_data_empty_drg(self, cleaner, sample_income_data, sample_dept_info):
        """测试空DRG数据抛出异常"""
        with pytest.raises(DataCleanerError):
            cleaner.merge_data(sample_income_data, pd.DataFrame(), sample_dept_info)

    def test_get_period_comparison_success(self, cleaner, sample_income_data, sample_drg_weights, sample_dept_info):
        """测试期间对比数据选取"""
        merged = cleaner.merge_data(sample_income_data, sample_drg_weights, sample_dept_info)
        baseline, current = cleaner.get_period_comparison(merged, '202501', '202502')

        assert len(baseline) == 2  # 2个科室
        assert len(current) == 2  # 2个科室
        assert all(baseline['month'] == '202501')
        assert all(current['month'] == '202502')

    def test_get_period_comparison_with_dept_filter(self, cleaner, sample_income_data, sample_drg_weights, sample_dept_info):
        """测试科室筛选"""
        merged = cleaner.merge_data(sample_income_data, sample_drg_weights, sample_dept_info)
        baseline, current = cleaner.get_period_comparison(
            merged, '202501', '202502', dept_codes=['D001']
        )

        assert len(baseline) == 1
        assert len(current) == 1
        assert all(baseline['dept_code'] == 'D001')

    def test_get_period_comparison_invalid_month(self, cleaner, sample_income_data, sample_drg_weights, sample_dept_info):
        """测试无效月份抛出异常"""
        merged = cleaner.merge_data(sample_income_data, sample_drg_weights, sample_dept_info)

        with pytest.raises(DataCleanerError):
            cleaner.get_period_comparison(merged, '202599', '202502')

        with pytest.raises(DataCleanerError):
            cleaner.get_period_comparison(merged, '202501', '202599')

    def test_get_monthly_summary(self, cleaner, sample_income_data, sample_drg_weights, sample_dept_info):
        """测试月度汇总"""
        merged = cleaner.merge_data(sample_income_data, sample_drg_weights, sample_dept_info)
        summary = cleaner.get_monthly_summary(merged)

        assert len(summary) == 4  # 2科室 * 2月份
        assert 'patient_count' in summary.columns
        assert 'income_amount' in summary.columns

    def test_get_dept_list(self, cleaner, sample_income_data, sample_drg_weights, sample_dept_info):
        """测试科室列表获取"""
        merged = cleaner.merge_data(sample_income_data, sample_drg_weights, sample_dept_info)
        depts = cleaner.get_dept_list(merged)

        assert len(depts) == 2
        assert depts[0]['dept_code'] == 'D001'
        assert depts[1]['dept_code'] == 'D002'

    def test_get_available_months(self, cleaner, sample_income_data):
        """测试可用月份获取"""
        months = cleaner.get_available_months(sample_income_data)

        assert len(months) == 2
        assert '202501' in months
        assert '202502' in months


class TestDataCleanerIntegration:
    """DataCleaner 集成测试"""

    def test_full_pipeline(self):
        """测试完整数据清洗和合并流程"""
        # 准备测试数据
        income_data = pd.DataFrame({
            'dept_code': ['D001', 'D001', 'D002', 'D002'],
            'dept_name': ['心内科', '心内科', '神经内科', '神经内科'],
            'month': [202501, 202502, 202501, 202502],
            'drg_code': ['DRG001', 'DRG001', 'DRG002', 'DRG002'],
            'patient_count': [10, 12, 8, 10],
            'income_amount': [152000, 182400, 96800, 121000]
        })

        drg_weights = pd.DataFrame({
            'drg_code': ['DRG001', 'DRG002'],
            'drg_name': ['急性心肌梗死伴并发症', '急性心肌梗死不伴并发症'],
            'mdc': ['MDC05', 'MDC05'],
            'weight': [1.52, 1.21]
        })

        dept_info = pd.DataFrame({
            'dept_code': ['D001', 'D002'],
            'dept_name': ['心内科', '神经内科'],
            'dept_type': ['内科', '内科']
        })

        # 执行数据清洗和合并
        cleaner = DataCleaner()

        # 清洗收入数据
        cleaned_income = cleaner.clean_income_data(income_data)
        assert len(cleaned_income) == 4
        assert 'is_anomaly' in cleaned_income.columns

        # 合并数据
        merged = cleaner.merge_data(cleaned_income, drg_weights, dept_info)
        assert len(merged) == 4

        # 期间对比
        baseline, current = cleaner.get_period_comparison(merged, '202501', '202502')
        assert len(baseline) == 2
        assert len(current) == 2

        # 验证基准月数据正确
        baseline_d001 = baseline[baseline['dept_code'] == 'D001'].iloc[0]
        assert baseline_d001['patient_count'] == 10
        assert baseline_d001['income_amount'] == 152000

        # 验证对比月数据正确
        current_d001 = current[current['dept_code'] == 'D001'].iloc[0]
        assert current_d001['patient_count'] == 12
        assert current_d001['income_amount'] == 182400
