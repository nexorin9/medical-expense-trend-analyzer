"""
回归分解引擎测试

测试 RegressionDecomposer 的多元回归分解功能
"""

import pytest
import pandas as pd
import numpy as np
from src.regression_engine import RegressionDecomposer, RegressionDecomposerError


# 模块级 fixtures
@pytest.fixture
def decomposer():
    """创建回归分解器实例"""
    return RegressionDecomposer()


@pytest.fixture
def multi_period_data():
    """多个月份的历史数据（用于训练）"""
    data = []
    for month_idx, month in enumerate(['202501', '202502', '202503', '202504', '202505', '202506']):
        data.append({
            'dept_code': 'D001',
            'dept_name': '心内科',
            'month': month,
            'drg_code': 'DRG001',
            'patient_count': 10 + month_idx * 2,
            'income_amount': (10 + month_idx * 2) * 1.5 * 1000,
            'weight': 1.5,
            'unit_weighted_income': 1000.0
        })
        data.append({
            'dept_code': 'D001',
            'dept_name': '心内科',
            'month': month,
            'drg_code': 'DRG002',
            'patient_count': 8 + month_idx,
            'income_amount': (8 + month_idx) * 1.2 * 1000,
            'weight': 1.2,
            'unit_weighted_income': 1000.0
        })
        data.append({
            'dept_code': 'D002',
            'dept_name': '神经内科',
            'month': month,
            'drg_code': 'DRG003',
            'patient_count': 12 + month_idx,
            'income_amount': (12 + month_idx) * 1.3 * 1000,
            'weight': 1.3,
            'unit_weighted_income': 1000.0
        })
    return pd.DataFrame(data)


@pytest.fixture
def baseline_data():
    """基准月测试数据"""
    return pd.DataFrame({
        'dept_code': ['D001', 'D001', 'D002'],
        'dept_name': ['心内科', '心内科', '神经内科'],
        'drg_code': ['DRG001', 'DRG002', 'DRG003'],
        'patient_count': [10, 8, 12],
        'income_amount': [15000, 9600, 15600],
        'weight': [1.5, 1.2, 1.3],
        'unit_weighted_income': [1000.0, 1000.0, 1000.0],
        'month': ['202501'] * 3
    })


@pytest.fixture
def current_data():
    """对比月测试数据"""
    return pd.DataFrame({
        'dept_code': ['D001', 'D001', 'D002'],
        'dept_name': ['心内科', '心内科', '神经内科'],
        'drg_code': ['DRG001', 'DRG002', 'DRG003'],
        'patient_count': [12, 10, 15],  # 人次增加
        'income_amount': [18000, 12000, 19500],  # 收入增加
        'weight': [1.5, 1.2, 1.3],  # 权重不变
        'unit_weighted_income': [1000.0, 1000.0, 1000.0],
        'month': ['202502'] * 3
    })


class TestRegressionDecomposer:
    """RegressionDecomposer 测试类"""

    def test_prepare_features(self, decomposer, baseline_data):
        """测试特征准备"""
        features = decomposer._prepare_features(baseline_data)

        assert 'dept_code' in features.columns
        assert 'avg_weight' in features.columns
        assert 'total_patients' in features.columns
        assert 'case_mix' in features.columns

    def test_fit_and_validate(self, decomposer, multi_period_data):
        """测试模型拟合"""
        result = decomposer.fit_and_validate(multi_period_data)

        assert 'r_squared' in result
        assert 'adj_r_squared' in result
        assert 'rmse' in result
        assert 'mae' in result
        assert 'n_observations' in result
        assert 'standardized_coefficients' in result
        assert 'coefficients' in result

        # 检查 R² 值合理
        assert 0 <= result['r_squared'] <= 1

        # 检查系数
        coefs = result['standardized_coefficients']
        assert 'avg_weight' in coefs
        assert 'total_patients' in coefs
        assert 'case_mix' in coefs

    def test_fit_insufficient_data(self, decomposer, baseline_data):
        """测试数据不足时的异常"""
        with pytest.raises(RegressionDecomposerError):
            decomposer.fit_and_validate(baseline_data, min_periods=6)

    def test_decompose_revenue(self, decomposer, multi_period_data, baseline_data, current_data):
        """测试收入分解"""
        # 先拟合模型
        decomposer.fit_and_validate(multi_period_data)

        # 分解两期数据
        result = decomposer.decompose_revenue(baseline_data, current_data)

        assert 'dept_code' in result
        assert 'baseline_income' in result
        assert 'current_income' in result
        assert 'absolute_change' in result
        assert 'factors' in result
        assert 'weight_factor' in result['factors']
        assert 'volume_factor' in result['factors']
        assert 'case_mix_factor' in result['factors']
        assert 'residual' in result['factors']

    def test_decompose_without_fit(self, decomposer, baseline_data, current_data):
        """测试未拟合模型时的异常"""
        with pytest.raises(RegressionDecomposerError):
            decomposer.decompose_revenue(baseline_data, current_data)

    def test_decomposition_summary(self, decomposer, multi_period_data, baseline_data, current_data):
        """测试多科室分解汇总"""
        # 先拟合模型
        decomposer.fit_and_validate(multi_period_data)

        # 获取汇总表
        summary = decomposer.get_decomposition_summary(baseline_data, current_data)

        assert isinstance(summary, pd.DataFrame)
        if len(summary) > 0:
            assert 'dept_code' in summary.columns
            assert 'weight_factor' in summary.columns
            assert 'volume_factor' in summary.columns

    def test_feature_importance(self, decomposer, multi_period_data):
        """测试因子重要性计算"""
        decomposer.fit_and_validate(multi_period_data)

        importance = decomposer.get_feature_importance()

        assert 'avg_weight' in importance
        assert 'total_patients' in importance
        assert 'case_mix' in importance

        # 重要性之和应该为 1
        total = sum(importance.values())
        assert abs(total - 1.0) < 0.01

    def test_feature_importance_without_fit(self, decomposer):
        """测试未拟合模型时获取重要性的异常"""
        with pytest.raises(RegressionDecomposerError):
            decomposer.get_feature_importance()


class TestRegressionEdgeCases:
    """边界情况测试"""

    def test_zero_income(self, decomposer):
        """测试零收入情况"""
        df = pd.DataFrame({
            'dept_code': ['D001', 'D001'],
            'dept_name': ['测试科', '测试科'],
            'month': ['202501', '202502'],
            'drg_code': ['DRG001', 'DRG001'],
            'patient_count': [0, 0],
            'income_amount': [0, 0],
            'weight': [1.0, 1.0],
            'unit_weighted_income': [np.nan, np.nan]
        })

        # 应该能处理零收入
        features = decomposer._prepare_features(df)
        assert features is not None

    def test_single_dept_multiple_periods(self, decomposer):
        """测试单科室多期间数据"""
        df = pd.DataFrame({
            'dept_code': ['D001'] * 3,
            'dept_name': ['测试科'] * 3,
            'month': ['202501', '202502', '202503'],
            'drg_code': ['DRG001', 'DRG001', 'DRG001'],
            'patient_count': [10, 12, 15],
            'income_amount': [10000, 12000, 15000],
            'weight': [1.0, 1.0, 1.0],
            'unit_weighted_income': [1000.0, 1000.0, 1000.0]
        })

        result = decomposer.fit_and_validate(df, min_periods=2)

        assert result['n_observations'] >= 2

    def test_decompose_nonexistent_dept(self, decomposer, multi_period_data, baseline_data, current_data):
        """测试不存在的科室"""
        decomposer.fit_and_validate(multi_period_data)

        # 尝试分解不存在的科室
        with pytest.raises(RegressionDecomposerError):
            decomposer.decompose_revenue(baseline_data, current_data, dept_code='NONEXISTENT')
