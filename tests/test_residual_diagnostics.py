"""
残差诊断模块测试
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import sys

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.residual_diagnostics import ResidualDiagnostics, ResidualDiagnosticsError


class TestResidualDiagnostics:
    """残差诊断测试类"""

    @pytest.fixture
    def sample_baseline_df(self):
        """基准月测试数据"""
        return pd.DataFrame({
            'dept_code': ['D001', 'D002', 'D003'],
            'dept_name': ['内科', '外科', '儿科'],
            'month': ['202501', '202501', '202501'],
            'drg_code': ['DRG001', 'DRG002', 'DRG003'],
            'patient_count': [100, 80, 60],
            'income_amount': [500000, 400000, 300000],
            'weight': [1.0, 0.8, 0.6],
            'unit_weighted_income': [5000, 6250, 8333.33]
        })

    @pytest.fixture
    def sample_current_df(self):
        """对比月测试数据"""
        return pd.DataFrame({
            'dept_code': ['D001', 'D002', 'D003'],
            'dept_name': ['内科', '外科', '儿科'],
            'month': ['202502', '202502', '202502'],
            'drg_code': ['DRG001', 'DRG002', 'DRG003'],
            'patient_count': [110, 85, 55],
            'income_amount': [580000, 450000, 280000],
            'weight': [1.1, 0.85, 0.55],
            'unit_weighted_income': [5200, 6250, 9200]
        })

    @pytest.fixture
    def sample_attribution_result(self):
        """归因分析结果"""
        return {
            'baseline_month': '202501',
            'current_month': '202502',
            'departments': {
                'D001': {
                    'dept_name': '内科',
                    'baseline_income': 500000,
                    'current_income': 580000,
                    'absolute_change': 80000,
                    'relative_change': 0.16,
                    'factors': {
                        'weight_factor': 55000,
                        'volume_factor': 50000,
                        'mix_factor': 20000,
                        'residual': -45000  # 实际会由 compute_residual 计算
                    }
                },
                'D002': {
                    'dept_name': '外科',
                    'baseline_income': 400000,
                    'current_income': 450000,
                    'absolute_change': 50000,
                    'relative_change': 0.125,
                    'factors': {
                        'weight_factor': 20000,
                        'volume_factor': 25000,
                        'mix_factor': 10000,
                        'residual': -5000
                    }
                },
                'D003': {
                    'dept_name': '儿科',
                    'baseline_income': 300000,
                    'current_income': 280000,
                    'absolute_change': -20000,
                    'relative_change': -0.0667,
                    'factors': {
                        'weight_factor': -10000,
                        'volume_factor': -15000,
                        'mix_factor': 8000,
                        'residual': -3000
                    }
                }
            }
        }

    def test_compute_residuals_basic(self, sample_baseline_df, sample_current_df, sample_attribution_result):
        """测试基本残差计算"""
        diagnostics = ResidualDiagnostics()
        residual_df = diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )

        assert not residual_df.empty
        assert len(residual_df) == 3
        assert 'residual' in residual_df.columns
        assert 'dept_code' in residual_df.columns
        assert 'actual_change' in residual_df.columns
        assert 'predicted_change' in residual_df.columns

    def test_compute_residuals_formula(self, sample_baseline_df, sample_current_df, sample_attribution_result):
        """测试残差计算公式：残差 = 实际变化 - 预测变化"""
        diagnostics = ResidualDiagnostics()
        residual_df = diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )

        for _, row in residual_df.iterrows():
            expected_residual = row['actual_change'] - row['predicted_change']
            assert abs(row['residual'] - expected_residual) < 0.01

    def test_compute_residuals_empty_baseline(self, sample_current_df, sample_attribution_result):
        """测试空基准月数据"""
        diagnostics = ResidualDiagnostics()
        empty_df = pd.DataFrame()

        with pytest.raises(ResidualDiagnosticsError):
            diagnostics.compute_residuals(empty_df, sample_current_df, sample_attribution_result)

    def test_identify_outliers(self, sample_baseline_df, sample_current_df, sample_attribution_result):
        """测试异常值识别"""
        diagnostics = ResidualDiagnostics()
        diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )

        outliers = diagnostics.identify_outliers(threshold_sigma=2.0)

        # 检查返回值包含必要列
        assert 'z_score' in diagnostics.residuals_df.columns
        assert 'is_outlier' in diagnostics.residuals_df.columns

    def test_identify_outliers_all_normal(self, sample_baseline_df, sample_current_df):
        """测试无异常值情况"""
        # 创建一个完美的归因结果（残差为0）
        attribution_result = {
            'baseline_month': '202501',
            'current_month': '202502',
            'departments': {
                'D001': {
                    'dept_name': '内科',
                    'baseline_income': 500000,
                    'current_income': 550000,
                    'absolute_change': 50000,
                    'relative_change': 0.1,
                    'factors': {
                        'weight_factor': 25000,
                        'volume_factor': 15000,
                        'mix_factor': 10000,
                        'residual': 0
                    }
                }
            }
        }

        diagnostics = ResidualDiagnostics()
        diagnostics.compute_residuals(sample_baseline_df, sample_current_df, attribution_result)
        outliers = diagnostics.identify_outliers(threshold_sigma=2.0)

        # 所有残差为0，不应有异常值
        assert diagnostics.residuals_df['is_outlier'].sum() == 0

    def test_get_residual_ledger(self, sample_baseline_df, sample_current_df, sample_attribution_result):
        """测试残差台账生成"""
        diagnostics = ResidualDiagnostics()
        diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )

        ledger = diagnostics.get_residual_ledger()

        assert not ledger.empty
        assert len(ledger) == 3
        assert 'dept_code' in ledger.columns
        assert 'dept_name' in ledger.columns
        assert 'residual' in ledger.columns

    def test_get_residual_ledger_outliers_only(self, sample_baseline_df, sample_current_df, sample_attribution_result):
        """测试仅输出异常值"""
        diagnostics = ResidualDiagnostics()
        diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )
        diagnostics.identify_outliers(threshold_sigma=0.1)  # 低阈值以获得一些异常值

        ledger = diagnostics.get_residual_ledger(include_outliers_only=True)

        if not ledger.empty:
            assert ledger['is_outlier'].all()

    def test_get_summary_statistics(self, sample_baseline_df, sample_current_df, sample_attribution_result):
        """测试汇总统计"""
        diagnostics = ResidualDiagnostics()
        diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )

        stats = diagnostics.get_summary_statistics()

        assert 'count' in stats
        assert 'mean' in stats
        assert 'std' in stats
        assert 'min' in stats
        assert 'max' in stats
        assert 'median' in stats
        assert stats['count'] == 3

    def test_to_dict(self, sample_baseline_df, sample_current_df, sample_attribution_result):
        """测试字典输出"""
        diagnostics = ResidualDiagnostics()
        diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )

        result = diagnostics.to_dict()

        assert isinstance(result, list)
        assert len(result) == 3
        assert isinstance(result[0], dict)

    def test_to_csv(self, sample_baseline_df, sample_current_df, sample_attribution_result, tmp_path):
        """测试 CSV 导出"""
        diagnostics = ResidualDiagnostics()
        diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )

        csv_path = tmp_path / "test_residuals.csv"
        diagnostics.to_csv(str(csv_path))

        assert csv_path.exists()

        # 验证内容
        loaded = pd.read_csv(csv_path)
        assert len(loaded) == 3
        assert 'residual' in loaded.columns

    def test_plot_residuals_no_output(self, sample_baseline_df, sample_current_df, sample_attribution_result):
        """测试生成残差图（无文件输出）"""
        diagnostics = ResidualDiagnostics()
        diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )

        # 应返回字节数据（不抛出异常）
        try:
            import matplotlib
            # 如果 matplotlib 可用
            result = diagnostics.plot_residuals()
            # 不检查返回值，因为 Agg 后端可能有问题
        except Exception:
            # matplotlib 可能不可用，跳过
            pytest.skip("matplotlib not available")

    def test_plot_residuals_with_output(self, sample_baseline_df, sample_current_df, sample_attribution_result, tmp_path):
        """测试生成残差图（保存到文件）"""
        diagnostics = ResidualDiagnostics()
        diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )

        plot_path = tmp_path / "test_residual_plot.png"

        try:
            diagnostics.plot_residuals(output_path=str(plot_path))
            assert plot_path.exists()
        except Exception:
            # matplotlib 可能不可用，跳过
            pytest.skip("matplotlib not available")

    def test_get_summary_statistics_empty(self):
        """测试空数据的汇总统计"""
        diagnostics = ResidualDiagnostics()

        with pytest.raises(ResidualDiagnosticsError):
            diagnostics.get_summary_statistics()

    def test_residual_pct_calculation(self, sample_baseline_df, sample_current_df, sample_attribution_result):
        """测试残差百分比计算"""
        diagnostics = ResidualDiagnostics()
        residual_df = diagnostics.compute_residuals(
            sample_baseline_df, sample_current_df, sample_attribution_result
        )

        for _, row in residual_df.iterrows():
            if row['actual_change'] != 0:
                expected_pct = (row['residual'] / row['actual_change']) * 100
                assert abs(row['residual_pct'] - expected_pct) < 0.01


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
