"""
归因分析引擎测试

测试 AttributionEngine 的各项归因计算功能
"""

import pytest
import pandas as pd
import numpy as np
from src.attribution_engine import AttributionEngine, AttributionError


class TestAttributionEngine:
    """AttributionEngine 测试类"""

    @pytest.fixture
    def engine(self):
        """创建归因分析引擎实例"""
        return AttributionEngine()

    @pytest.fixture
    def sample_baseline(self):
        """基准月测试数据"""
        return pd.DataFrame({
            'dept_code': ['D001', 'D001', 'D002', 'D002'],
            'dept_name': ['心内科', '心内科', '神经内科', '神经内科'],
            'drg_code': ['DRG001', 'DRG002', 'DRG003', 'DRG004'],
            'patient_count': [10, 20, 15, 25],
            'income_amount': [15200, 24200, 16200, 27000],  # 人次×权重×1000
            'weight': [1.52, 1.21, 1.08, 0.89],
            'unit_weighted_income': [1000.0, 1000.0, 1000.0, 1000.0]
        })

    @pytest.fixture
    def sample_current(self):
        """对比月测试数据"""
        return pd.DataFrame({
            'dept_code': ['D001', 'D001', 'D002', 'D002'],
            'dept_name': ['心内科', '心内科', '神经内科', '神经内科'],
            'drg_code': ['DRG001', 'DRG002', 'DRG003', 'DRG004'],
            'patient_count': [12, 22, 18, 20],  # 人次增加
            'income_amount': [18240, 26620, 19440, 21600],
            'weight': [1.52, 1.21, 1.08, 0.89],  # 权重不变
            'unit_weighted_income': [1000.0, 1000.0, 1000.0, 1000.0]
        })

    def test_compute_weight_factor(self, engine, sample_baseline, sample_current):
        """测试权重因子计算"""
        # 由于权重不变，权重因子应该接近0
        result = engine.compute_weight_factor(sample_baseline, sample_current)

        assert 'D001' in result
        assert 'D002' in result
        # 权重未变，权重因子应该为0
        assert abs(result['D001']) < 0.01
        assert abs(result['D002']) < 0.01

    def test_compute_volume_factor(self, engine, sample_baseline, sample_current):
        """测试服务量因子计算"""
        result = engine.compute_volume_factor(sample_baseline, sample_current)

        assert 'D001' in result
        assert 'D002' in result
        # D001: 人次增加 (10→12, 20→22)，服务量因子应该为正
        assert result['D001'] > 0
        # D002: 人次结构变化 (DRG003: 15→18增加, DRG004: 25→20减少)
        # 人次净变化取决于具体情况，测试仅验证返回值有效
        assert isinstance(result['D002'], float)

    def test_compute_mix_factor(self, engine, sample_baseline, sample_current):
        """测试病种结构因子计算"""
        result = engine.compute_mix_factor(sample_baseline, sample_current)

        assert 'D001' in result
        assert 'D002' in result
        # unit_weighted_income 不变，病种结构因子应该为0
        assert abs(result['D001']) < 0.01
        assert abs(result['D002']) < 0.01

    def test_compute_residual(self, engine, sample_baseline, sample_current):
        """测试残差计算"""
        weight_factor = engine.compute_weight_factor(sample_baseline, sample_current)
        volume_factor = engine.compute_volume_factor(sample_baseline, sample_current)
        mix_factor = engine.compute_mix_factor(sample_baseline, sample_current)

        result = engine.compute_residual(
            sample_baseline, sample_current,
            weight_factor, volume_factor, mix_factor
        )

        assert 'D001' in result
        assert 'D002' in result

    def test_compute_total_revenue_change(self, engine, sample_baseline, sample_current):
        """测试总收入变化计算"""
        result = engine.compute_total_revenue_change(sample_baseline, sample_current)

        assert 'D001' in result
        assert 'D002' in result
        # D001: 收入应该增加（人次增加）
        assert result['D001']['absolute_change'] > 0
        # D002: 由于DRG004人次减少25→20且权重高，收入可能下降
        assert 'absolute_change' in result['D002']

    def test_analyze(self, engine, sample_baseline, sample_current):
        """测试完整归因分析"""
        result = engine.analyze(
            sample_baseline, sample_current,
            '202501', '202502'
        )

        assert result['baseline_month'] == '202501'
        assert result['current_month'] == '202502'
        assert 'D001' in result['departments']
        assert 'D002' in result['departments']

        # 验证各因子存在
        d001 = result['departments']['D001']
        assert 'weight_factor' in d001['factors']
        assert 'volume_factor' in d001['factors']
        assert 'mix_factor' in d001['factors']
        assert 'residual' in d001['factors']

        # 验证因子之和建议等于总收入变化
        assert d001['verification'] == True or abs(d001['factor_sum'] - d001['absolute_change']) < 1.0

    def test_analyze_empty_baseline(self, engine, sample_current):
        """测试空基准月数据异常"""
        empty_df = pd.DataFrame()

        with pytest.raises(AttributionError):
            engine.analyze(empty_df, sample_current, '202501', '202502')

    def test_analyze_empty_current(self, engine, sample_baseline):
        """测试空对比月数据异常"""
        empty_df = pd.DataFrame()

        with pytest.raises(AttributionError):
            engine.analyze(sample_baseline, empty_df, '202501', '202502')

    def test_get_factor_summary(self, engine, sample_baseline, sample_current):
        """测试因子汇总表格"""
        analysis_result = engine.analyze(
            sample_baseline, sample_current,
            '202501', '202502'
        )

        df = engine.get_factor_summary(analysis_result)

        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2
        assert 'weight_factor' in df.columns
        assert 'volume_factor' in df.columns
        assert 'mix_factor' in df.columns
        assert 'residual' in df.columns

    def test_get_total_summary(self, engine, sample_baseline, sample_current):
        """测试合计汇总"""
        analysis_result = engine.analyze(
            sample_baseline, sample_current,
            '202501', '202502'
        )

        total = engine.get_total_summary(analysis_result)

        assert 'baseline_income' in total
        assert 'current_income' in total
        assert 'absolute_change' in total
        assert 'weight_factor' in total
        assert 'volume_factor' in total
        assert 'mix_factor' in total
        assert 'residual' in total

    def test_weight_change_scenario(self, engine):
        """测试权重变化场景"""
        # 基准月：DRG001 权重 1.0，10人次
        baseline = pd.DataFrame({
            'dept_code': ['D001'],
            'dept_name': ['测试科'],
            'drg_code': ['DRG001'],
            'patient_count': [10],
            'income_amount': [10000],
            'weight': [1.0],
            'unit_weighted_income': [1000.0]
        })

        # 对比月：DRG001 权重变为 1.5（权重增加），人次不变
        current = pd.DataFrame({
            'dept_code': ['D001'],
            'dept_name': ['测试科'],
            'drg_code': ['DRG001'],
            'patient_count': [10],  # 人次不变
            'income_amount': [15000],  # 收入按比例增加
            'weight': [1.5],  # 权重增加50%
            'unit_weighted_income': [1000.0]  # 单位权重收入不变
        })

        result = engine.compute_weight_factor(baseline, current)

        # 权重因子应该显著为正（约5000 = ΔW×P×U = 0.5×10×1000）
        assert result['D001'] > 4000
        assert result['D001'] < 6000

    def test_volume_change_scenario(self, engine):
        """测试服务量变化场景"""
        # 基准月：10人次
        baseline = pd.DataFrame({
            'dept_code': ['D001'],
            'dept_name': ['测试科'],
            'drg_code': ['DRG001'],
            'patient_count': [10],
            'income_amount': [10000],
            'weight': [1.0],
            'unit_weighted_income': [1000.0]
        })

        # 对比月：15人次（人次增加50%）
        current = pd.DataFrame({
            'dept_code': ['D001'],
            'dept_name': ['测试科'],
            'drg_code': ['DRG001'],
            'patient_count': [15],  # 人次增加50%
            'income_amount': [15000],
            'weight': [1.0],  # 权重不变
            'unit_weighted_income': [1000.0]
        })

        result = engine.compute_volume_factor(baseline, current)

        # 服务量因子应该显著为正（约5000 = ΔP×W×U = 5×1.0×1000）
        assert result['D001'] > 4000
        assert result['D001'] < 6000

    def test_mix_change_scenario(self, engine):
        """测试病种结构变化场景"""
        # 基准月：高权重DRG为主
        baseline = pd.DataFrame({
            'dept_code': ['D001'],
            'dept_name': ['测试科'],
            'drg_code': ['DRG001'],
            'patient_count': [10],
            'income_amount': [20000],  # 高收入（高权重病种）
            'weight': [2.0],
            'unit_weighted_income': [1000.0]
        })

        # 对比月：低权重DRG为主
        current = pd.DataFrame({
            'dept_code': ['D001'],
            'dept_name': ['测试科'],
            'drg_code': ['DRG002'],
            'patient_count': [10],  # 人次相同
            'income_amount': [10000],  # 低收入（低权重病种）
            'weight': [1.0],
            'unit_weighted_income': [1000.0]
        })

        result = engine.compute_mix_factor(baseline, current)

        # 病种结构因子应该为负（病种结构变差）
        assert result['D001'] < 0


class TestAttributionEdgeCases:
    """边界情况测试"""

    @pytest.fixture
    def engine(self):
        return AttributionEngine()

    def test_zero_patient_count(self, engine):
        """测试零人次情况"""
        baseline = pd.DataFrame({
            'dept_code': ['D001'],
            'dept_name': ['测试科'],
            'drg_code': ['DRG001'],
            'patient_count': [0],  # 零人次
            'income_amount': [0],
            'weight': [1.5],
            'unit_weighted_income': [np.nan]  # 无法计算单位权重收入
        })

        current = pd.DataFrame({
            'dept_code': ['D001'],
            'dept_name': ['测试科'],
            'drg_code': ['DRG001'],
            'patient_count': [10],
            'income_amount': [15000],
            'weight': [1.5],
            'unit_weighted_income': [1000.0]
        })

        # 应该能正常处理，不抛出异常
        result = engine.analyze(baseline, current, '202501', '202502')
        assert 'D001' in result['departments']

    def test_same_data(self, engine):
        """测试两期数据完全相同"""
        data = pd.DataFrame({
            'dept_code': ['D001'],
            'dept_name': ['测试科'],
            'drg_code': ['DRG001'],
            'patient_count': [10],
            'income_amount': [10000],
            'weight': [1.0],
            'unit_weighted_income': [1000.0]
        })

        result = engine.analyze(data, data.copy(), '202501', '202502')

        d001 = result['departments']['D001']
        # 完全相同的数据，所有因子应该接近0
        assert abs(d001['absolute_change']) < 0.01
        assert abs(d001['factors']['weight_factor']) < 0.01
        assert abs(d001['factors']['volume_factor']) < 0.01
        assert abs(d001['factors']['mix_factor']) < 0.01
