"""
测试 Ledger 格式化器
"""

import pytest
import pandas as pd
import os
import tempfile
from src.ledger_formatter import LedgerFormatter, LedgerFormatterError


# 模拟归因分析结果数据
def create_mock_analysis_result():
    """创建模拟归因分析结果"""
    return {
        'baseline_month': '202501',
        'current_month': '202502',
        'departments': {
            'D001': {
                'dept_name': '心内科',
                'baseline_income': 1000000,
                'current_income': 1200000,
                'absolute_change': 200000,
                'relative_change': 0.20,
                'factors': {
                    'weight_factor': 80000,
                    'volume_factor': 100000,
                    'mix_factor': 15000,
                    'residual': 5000
                },
                'factor_sum': 200000,
                'verification': True
            },
            'D002': {
                'dept_name': '呼吸科',
                'baseline_income': 800000,
                'current_income': 880000,
                'absolute_change': 80000,
                'relative_change': 0.10,
                'factors': {
                    'weight_factor': 30000,
                    'volume_factor': 40000,
                    'mix_factor': 8000,
                    'residual': 2000
                },
                'factor_sum': 80000,
                'verification': True
            }
        }
    }


class TestLedgerFormatter:
    """Ledger 格式化器测试类"""

    def setup_method(self):
        """测试前准备"""
        self.formatter = LedgerFormatter()
        self.mock_result = create_mock_analysis_result()

    def test_format_attribution_ledger_with_details(self):
        """测试台账格式化（展开因子明细）"""
        df = self.formatter.format_attribution_ledger(
            self.mock_result,
            include_details=True
        )

        # 验证列名正确
        expected_columns = [
            '基准月', '对比月', '科室编码', '科室名称', '因子类型', '因子代码',
            '基准期收入', '对比期收入', '收入变化', '变化率', '因子贡献', '贡献占比(%)', '验证通过'
        ]
        assert list(df.columns) == expected_columns

        # 验证数据行数：2个科室 × 4个因子 = 8行
        assert len(df) == 8

        # 验证科室编码
        dept_codes = df['科室编码'].unique()
        assert 'D001' in dept_codes
        assert 'D002' in dept_codes

        # 验证因子类型
        factor_types = df['因子类型'].unique()
        assert 'DRG权重因子' in factor_types
        assert '服务量因子' in factor_types
        assert '病种结构因子' in factor_types
        assert '残差/交互项' in factor_types

    def test_format_attribution_ledger_without_details(self):
        """测试台账格式化（只显示汇总）"""
        df = self.formatter.format_attribution_ledger(
            self.mock_result,
            include_details=False
        )

        # 验证数据行数：2个科室 = 2行
        assert len(df) == 2

        # 验证只显示合计行
        assert all(df['因子类型'] == '合计')

    def test_format_summary_ledger(self):
        """测试汇总 Ledger"""
        df = self.formatter.format_summary_ledger(self.mock_result)

        # 验证包含汇总行
        total_rows = df[df['科室编码'] == 'TOTAL']
        assert len(total_rows) > 0

        # 验证合计收入正确
        total_row = total_rows.iloc[0]
        assert total_row['基准期收入'] == 1800000  # 1000000 + 800000
        assert total_row['对比期收入'] == 2080000  # 1200000 + 880000

        # 验证因子贡献合计
        assert total_row['DRG权重因子贡献'] == 110000  # 80000 + 30000
        assert total_row['服务量因子贡献'] == 140000  # 100000 + 40000
        assert total_row['病种结构因子贡献'] == 23000  # 15000 + 8000
        assert total_row['残差贡献'] == 7000  # 5000 + 2000

    def test_to_dict(self):
        """测试字典输出格式"""
        result = self.formatter.to_dict(self.mock_result)

        # 验证顶层结构
        assert 'baseline_month' in result
        assert 'current_month' in result
        assert 'departments' in result
        assert 'summary' in result

        assert result['baseline_month'] == '202501'
        assert result['current_month'] == '202502'

        # 验证科室列表
        assert len(result['departments']) == 2

        # 验证第一个科室结构
        dept1 = result['departments'][0]
        assert 'dept_code' in dept1
        assert 'dept_name' in dept1
        assert 'factors' in dept1
        assert 'baseline_income' in dept1
        assert 'current_income' in dept1
        assert 'absolute_change' in dept1
        assert 'relative_change' in dept1

        # 验证因子结构
        assert len(dept1['factors']) == 4
        factor_keys = [f['factor_key'] for f in dept1['factors']]
        assert 'weight_factor' in factor_keys
        assert 'volume_factor' in factor_keys
        assert 'mix_factor' in factor_keys
        assert 'residual' in factor_keys

    def test_to_csv_detail(self):
        """测试 CSV 导出（明细）"""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, 'detail_ledger.csv')

            self.formatter.to_csv(
                self.mock_result,
                filepath,
                ledger_type='detail'
            )

            # 验证文件存在
            assert os.path.exists(filepath)

            # 验证文件内容
            df = pd.read_csv(filepath)
            assert len(df) == 8  # 2科室 × 4因子

    def test_to_csv_summary(self):
        """测试 CSV 导出（汇总）"""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, 'summary_ledger.csv')

            self.formatter.to_csv(
                self.mock_result,
                filepath,
                ledger_type='summary'
            )

            # 验证文件存在
            assert os.path.exists(filepath)

            # 验证文件内容
            df = pd.read_csv(filepath)
            assert len(df) > 0

    def test_to_csv_invalid_type(self):
        """测试 CSV 导出（无效类型）"""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, 'test.csv')

            with pytest.raises(LedgerFormatterError):
                self.formatter.to_csv(self.mock_result, filepath, ledger_type='invalid')

    def test_format_percentage(self):
        """测试百分比格式化"""
        # 正常情况
        assert self.formatter.format_percentage(50, 100) == 50.0
        assert self.formatter.format_percentage(25, 100) == 25.0

        # 零总数
        assert self.formatter.format_percentage(50, 0) == 0.0

        # 小数位
        assert self.formatter.format_percentage(33, 100, decimal_places=1) == 33.0
        assert self.formatter.format_percentage(1, 3, decimal_places=2) == 33.33

    def test_format_cumulative(self):
        """测试累计贡献计算"""
        df = pd.DataFrame({
            '科室名称': ['科室A', '科室B', '科室C'],
            '因子贡献': [100, 200, 300],
            '收入变化': [600, 600, 600]
        })

        result = self.formatter.format_cumulative(df, '因子贡献')

        assert '累计贡献' in result.columns
        assert result['累计贡献'].iloc[0] == 100
        assert result['累计贡献'].iloc[1] == 300
        assert result['累计贡献'].iloc[2] == 600

        assert '累计贡献占比(%)' in result.columns

    def test_format_horizontal_comparison(self):
        """测试横向对比格式"""
        result1 = create_mock_analysis_result()
        result2 = {
            'baseline_month': '202502',
            'current_month': '202503',
            'departments': {
                'D001': {
                    'dept_name': '心内科',
                    'baseline_income': 1200000,
                    'current_income': 1350000,
                    'absolute_change': 150000,
                    'relative_change': 0.125,
                    'factors': {
                        'weight_factor': 60000,
                        'volume_factor': 70000,
                        'mix_factor': 15000,
                        'residual': 5000
                    },
                    'factor_sum': 150000,
                    'verification': True
                }
            }
        }

        df = self.formatter.format_horizontal_comparison([result1, result2])

        # 验证列
        assert '科室编码' in df.columns
        assert '科室名称' in df.columns
        assert '期间' in df.columns
        assert 'DRG权重因子' in df.columns

        # 验证期间标签
        assert '202501→202502' in df['期间'].values
        assert '202502→202503' in df['期间'].values

    def test_format_vertical_comparison(self):
        """测试纵向对比格式"""
        result1 = create_mock_analysis_result()
        result2 = {
            'baseline_month': '202502',
            'current_month': '202503',
            'departments': {
                'D001': {
                    'dept_name': '心内科',
                    'baseline_income': 1200000,
                    'current_income': 1350000,
                    'absolute_change': 150000,
                    'relative_change': 0.125,
                    'factors': {
                        'weight_factor': 60000,
                        'volume_factor': 70000,
                        'mix_factor': 15000,
                        'residual': 5000
                    },
                    'factor_sum': 150000,
                    'verification': True
                }
            }
        }

        df = self.formatter.format_vertical_comparison([result1, result2], 'D001')

        # 验证有两行（两个期间）
        assert len(df) == 2

        # 验证期间列
        assert '202501→202502' in df['期间'].values
        assert '202502→202503' in df['期间'].values

    def test_invalid_analysis_result(self):
        """测试无效的分析结果"""
        # 空结果
        with pytest.raises(LedgerFormatterError):
            self.formatter.format_attribution_ledger({})

        # 无 departments 键
        with pytest.raises(LedgerFormatterError):
            self.formatter.format_attribution_ledger({'baseline_month': '202501'})

    def test_factor_percentage_calculation(self):
        """测试因子贡献百分比计算"""
        df = self.formatter.format_attribution_ledger(self.mock_result)

        # 心内科的收入变化是 200000
        dept1_rows = df[df['科室编码'] == 'D001']

        # DRG权重因子贡献 80000，占比应为 40%
        weight_row = dept1_rows[dept1_rows['因子代码'] == 'weight_factor']
        assert weight_row['贡献占比(%)'].iloc[0] == 40.0

        # 服务量因子贡献 100000，占比应为 50%
        volume_row = dept1_rows[dept1_rows['因子代码'] == 'volume_factor']
        assert volume_row['贡献占比(%)'].iloc[0] == 50.0

    def test_zero_change_handling(self):
        """测试零变化情况处理"""
        zero_change_result = {
            'baseline_month': '202501',
            'current_month': '202502',
            'departments': {
                'D001': {
                    'dept_name': '心内科',
                    'baseline_income': 1000000,
                    'current_income': 1000000,
                    'absolute_change': 0,
                    'relative_change': 0,
                    'factors': {
                        'weight_factor': 0,
                        'volume_factor': 0,
                        'mix_factor': 0,
                        'residual': 0
                    },
                    'factor_sum': 0,
                    'verification': True
                }
            }
        }

        df = self.formatter.format_attribution_ledger(zero_change_result)

        # 验证零变化时贡献占比为 0
        assert all(df['贡献占比(%)'] == 0.0)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
