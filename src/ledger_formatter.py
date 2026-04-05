"""
Ledger 格式化输出模块 - 将归因分析结果格式化为台账式表格

提供台账式表格、汇总 Ledger、CSV 导出、字典输出等功能。
"""

import pandas as pd
import csv
from typing import Dict, List, Any, Optional


class LedgerFormatterError(Exception):
    """Ledger 格式化异常"""
    pass


class LedgerFormatter:
    """
    Ledger 格式化器类

    将归因分析结果格式化为：
    1. 台账式表格（科室、因子、贡献金额、贡献比例）
    2. 汇总 Ledger（全部科室合计）
    3. CSV 导出
    4. 字典列表（供 Web API 使用）
    """

    def __init__(self):
        """初始化 Ledger 格式化器"""
        pass

    def format_attribution_ledger(
        self,
        analysis_result: Dict[str, Any],
        include_details: bool = True
    ) -> pd.DataFrame:
        """
        将归因结果格式化为台账式表格

        台账格式包含：科室、因子、贡献金额、贡献比例

        Args:
            analysis_result: AttributionEngine.analyze() 返回的结果
            include_details: 是否包含明细因子（True=展开每个因子，False=只显示汇总）

        Returns:
            台账式表格 DataFrame
        """
        if not analysis_result or 'departments' not in analysis_result:
            raise LedgerFormatterError("无效的归因分析结果")

        rows = []
        baseline_month = analysis_result.get('baseline_month', '')
        current_month = analysis_result.get('current_month', '')

        for dept_code, dept_data in analysis_result['departments'].items():
            dept_name = dept_data.get('dept_name', dept_code)
            baseline_income = dept_data.get('baseline_income', 0)
            current_income = dept_data.get('current_income', 0)
            absolute_change = dept_data.get('absolute_change', 0)
            relative_change = dept_data.get('relative_change', 0)
            factors = dept_data.get('factors', {})

            if include_details:
                # 展开每个因子为单独一行
                factor_names = {
                    'weight_factor': 'DRG权重因子',
                    'volume_factor': '服务量因子',
                    'mix_factor': '病种结构因子',
                    'residual': '残差/交互项'
                }

                for factor_key, factor_name in factor_names.items():
                    factor_value = factors.get(factor_key, 0)
                    # 计算因子占总变化的百分比
                    if absolute_change != 0:
                        factor_pct = (factor_value / absolute_change) * 100
                    else:
                        factor_pct = 0.0

                    rows.append({
                        '基准月': baseline_month,
                        '对比月': current_month,
                        '科室编码': dept_code,
                        '科室名称': dept_name,
                        '因子类型': factor_name,
                        '因子代码': factor_key,
                        '基准期收入': baseline_income,
                        '对比期收入': current_income,
                        '收入变化': absolute_change,
                        '变化率': relative_change,
                        '因子贡献': factor_value,
                        '贡献占比(%)': round(factor_pct, 2),
                        '验证通过': dept_data.get('verification', False)
                    })
            else:
                # 只显示汇总行
                total_factor = sum(factors.values())
                rows.append({
                    '基准月': baseline_month,
                    '对比月': current_month,
                    '科室编码': dept_code,
                    '科室名称': dept_name,
                    '因子类型': '合计',
                    '因子代码': 'total',
                    '基准期收入': baseline_income,
                    '对比期收入': current_income,
                    '收入变化': absolute_change,
                    '变化率': relative_change,
                    '因子贡献': total_factor,
                    '贡献占比(%)': 100.0,
                    '验证通过': dept_data.get('verification', False)
                })

        return pd.DataFrame(rows)

    def format_summary_ledger(self, analysis_result: Dict[str, Any]) -> pd.DataFrame:
        """
        输出汇总 Ledger（全部科室合计）

        Args:
            analysis_result: AttributionEngine.analyze() 返回的结果

        Returns:
            汇总台账 DataFrame
        """
        if not analysis_result or 'departments' not in analysis_result:
            raise LedgerFormatterError("无效的归因分析结果")

        # 计算各因子合计
        total_baseline = 0.0
        total_current = 0.0
        total_change = 0.0
        total_weight = 0.0
        total_volume = 0.0
        total_mix = 0.0
        total_residual = 0.0

        for dept_data in analysis_result['departments'].values():
            total_baseline += dept_data.get('baseline_income', 0)
            total_current += dept_data.get('current_income', 0)
            total_change += dept_data.get('absolute_change', 0)
            factors = dept_data.get('factors', {})
            total_weight += factors.get('weight_factor', 0)
            total_volume += factors.get('volume_factor', 0)
            total_mix += factors.get('mix_factor', 0)
            total_residual += factors.get('residual', 0)

        total_factor_sum = total_weight + total_volume + total_mix + total_residual
        relative_change = (total_change / total_baseline) if total_baseline != 0 else 0

        baseline_month = analysis_result.get('baseline_month', '')
        current_month = analysis_result.get('current_month', '')

        # 构建汇总行
        summary_rows = [
            {
                '基准月': baseline_month,
                '对比月': current_month,
                '科室编码': 'TOTAL',
                '科室名称': '全部科室合计',
                '基准期收入': total_baseline,
                '对比期收入': total_current,
                '收入变化': total_change,
                '变化率': relative_change,
                'DRG权重因子贡献': total_weight,
                '服务量因子贡献': total_volume,
                '病种结构因子贡献': total_mix,
                '残差贡献': total_residual,
                '因子合计': total_factor_sum,
                '验证差值': round(total_change - total_factor_sum, 2)
            }
        ]

        # 展开各因子明细
        factor_details = [
            ('DRG权重因子', total_weight),
            ('服务量因子', total_volume),
            ('病种结构因子', total_mix),
            ('残差/交互项', total_residual)
        ]

        for factor_name, factor_value in factor_details:
            if total_change != 0:
                factor_pct = (factor_value / total_change) * 100
            else:
                factor_pct = 0.0

            summary_rows.append({
                '基准月': baseline_month,
                '对比月': current_month,
                '科室编码': 'TOTAL',
                '科室名称': '全部科室合计',
                '基准期收入': total_baseline,
                '对比期收入': total_current,
                '收入变化': total_change,
                '变化率': relative_change,
                'DRG权重因子贡献': total_weight,
                '服务量因子贡献': total_volume,
                '病种结构因子贡献': total_mix,
                '残差贡献': total_residual,
                '因子合计': total_factor_sum,
                '验证差值': round(total_change - total_factor_sum, 2),
                '因子明细': factor_name,
                '因子贡献': factor_value,
                '贡献占比(%)': round(factor_pct, 2)
            })

        return pd.DataFrame(summary_rows)

    def to_csv(
        self,
        analysis_result: Dict[str, Any],
        filepath: str,
        ledger_type: str = 'detail'
    ) -> None:
        """
        将归因结果导出为 CSV 文件

        Args:
            analysis_result: 归因分析结果
            filepath: 导出文件路径
            ledger_type: 台账类型 ('detail'=明细, 'summary'=汇总)

        Raises:
            LedgerFormatterError: 导出失败
        """
        if ledger_type == 'detail':
            df = self.format_attribution_ledger(analysis_result, include_details=True)
        elif ledger_type == 'summary':
            df = self.format_summary_ledger(analysis_result)
        else:
            raise LedgerFormatterError(f"不支持的台账类型: {ledger_type}")

        try:
            df.to_csv(filepath, index=False, encoding='utf-8-sig')
        except Exception as e:
            raise LedgerFormatterError(f"CSV 导出失败: {str(e)}")

    def to_dict(self, analysis_result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        将归因结果转换为字典列表（供 Web API 使用）

        Args:
            analysis_result: 归因分析结果

        Returns:
            归因结果字典列表
        """
        if not analysis_result or 'departments' not in analysis_result:
            raise LedgerFormatterError("无效的归因分析结果")

        result = {
            'baseline_month': analysis_result.get('baseline_month', ''),
            'current_month': analysis_result.get('current_month', ''),
            'departments': []
        }

        for dept_code, dept_data in analysis_result['departments'].items():
            factors = dept_data.get('factors', {})
            absolute_change = dept_data.get('absolute_change', 0)

            # 计算各因子贡献占比
            factor_details = []
            for factor_key, factor_name in [
                ('weight_factor', 'DRG权重因子'),
                ('volume_factor', '服务量因子'),
                ('mix_factor', '病种结构因子'),
                ('residual', '残差/交互项')
            ]:
                factor_value = factors.get(factor_key, 0)
                factor_pct = (factor_value / absolute_change * 100) if absolute_change != 0 else 0.0

                factor_details.append({
                    'factor_key': factor_key,
                    'factor_name': factor_name,
                    'factor_value': factor_value,
                    'factor_percentage': round(factor_pct, 2)
                })

            dept_record = {
                'dept_code': dept_code,
                'dept_name': dept_data.get('dept_name', dept_code),
                'baseline_income': dept_data.get('baseline_income', 0),
                'current_income': dept_data.get('current_income', 0),
                'absolute_change': absolute_change,
                'relative_change': dept_data.get('relative_change', 0),
                'factors': factor_details,
                'total_factor_contribution': sum(factors.values()),
                'verification': dept_data.get('verification', False)
            }
            result['departments'].append(dept_record)

        # 添加汇总信息
        total_baseline = sum(d.get('baseline_income', 0) for d in result['departments'])
        total_current = sum(d.get('current_income', 0) for d in result['departments'])
        total_change = total_current - total_baseline

        result['summary'] = {
            'total_baseline_income': total_baseline,
            'total_current_income': total_current,
            'total_absolute_change': total_change,
            'total_relative_change': (total_change / total_baseline) if total_baseline != 0 else 0
        }

        return result

    def format_percentage(
        self,
        value: float,
        total: float,
        decimal_places: int = 2
    ) -> float:
        """
        计算百分比

        Args:
            value: 数值
            total: 总数
            decimal_places: 小数位数

        Returns:
            百分比值
        """
        if total == 0:
            return 0.0
        return round((value / total) * 100, decimal_places)

    def format_cumulative(self, df: pd.DataFrame, value_column: str) -> pd.DataFrame:
        """
        添加累计贡献列

        Args:
            df: 台账 DataFrame
            value_column: 数值列名

        Returns:
            添加了累计贡献列的 DataFrame
        """
        result = df.copy()
        result['累计贡献'] = result[value_column].cumsum()
        if '收入变化' in result.columns:
            total_change = result['收入变化'].iloc[0] if len(result) > 0 else 0
            if total_change != 0:
                result['累计贡献占比(%)'] = round(
                    (result['累计贡献'] / total_change) * 100, 2
                )
        return result

    def format_horizontal_comparison(
        self,
        analysis_results: List[Dict[str, Any]]
    ) -> pd.DataFrame:
        """
        横向对比格式（多期对比）

        将多个分析结果并排展示，便于科室间横向对比

        Args:
            analysis_results: 多个分析结果列表

        Returns:
            横向对比 DataFrame
        """
        rows = []

        for result in analysis_results:
            baseline_month = result.get('baseline_month', '')
            current_month = result.get('current_month', '')
            period_label = f"{baseline_month}→{current_month}"

            for dept_code, dept_data in result['departments'].items():
                dept_name = dept_data.get('dept_name', dept_code)
                factors = dept_data.get('factors', {})

                row = {
                    '科室编码': dept_code,
                    '科室名称': dept_name,
                    '期间': period_label,
                    '基准期收入': dept_data.get('baseline_income', 0),
                    '对比期收入': dept_data.get('current_income', 0),
                    '收入变化': dept_data.get('absolute_change', 0),
                    'DRG权重因子': factors.get('weight_factor', 0),
                    '服务量因子': factors.get('volume_factor', 0),
                    '病种结构因子': factors.get('mix_factor', 0),
                    '残差': factors.get('residual', 0)
                }
                rows.append(row)

        return pd.DataFrame(rows)

    def format_vertical_comparison(
        self,
        analysis_results: List[Dict[str, Any]],
        dept_code: str
    ) -> pd.DataFrame:
        """
        纵向对比格式（单科室多期对比）

        Args:
            analysis_results: 多个分析结果列表
            dept_code: 科室代码

        Returns:
            纵向对比 DataFrame
        """
        rows = []

        for result in analysis_results:
            baseline_month = result.get('baseline_month', '')
            current_month = result.get('current_month', '')
            period_label = f"{baseline_month}→{current_month}"

            dept_data = result['departments'].get(dept_code)
            if dept_data:
                factors = dept_data.get('factors', {})

                row = {
                    '期间': period_label,
                    '基准期收入': dept_data.get('baseline_income', 0),
                    '对比期收入': dept_data.get('current_income', 0),
                    '收入变化': dept_data.get('absolute_change', 0),
                    'DRG权重因子': factors.get('weight_factor', 0),
                    '服务量因子': factors.get('volume_factor', 0),
                    '病种结构因子': factors.get('mix_factor', 0),
                    '残差': factors.get('residual', 0)
                }
                rows.append(row)

        return pd.DataFrame(rows)
