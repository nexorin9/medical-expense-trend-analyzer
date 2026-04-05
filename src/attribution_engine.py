"""
归因分析核心引擎 - 将科室收入变化分解为DRG权重因子、服务量因子、病种结构因子

使用因素分解法（Index Decomposition Analysis）中的加权交叉法进行归因计算。
收入 = Σ(人次 × 权重 × 单位权重收入)
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any

try:
    from src.regression_engine import RegressionDecomposer, RegressionDecomposerError
    HAS_REGRESSION = True
except ImportError:
    HAS_REGRESSION = False


class AttributionError(Exception):
    """归因分析异常"""
    pass


class AttributionEngine:
    """
    归因分析引擎类

    将科室月度收入变化分解为：
    1. DRG权重因子（权重变化对收入的贡献）
    2. 服务量因子（人次变化对收入的贡献）
    3. 病种结构因子（DRG分布结构变化对收入的贡献）
    4. 残差/交互项（无法归因的因素）
    """

    def __init__(self):
        """初始化归因分析引擎"""
        pass

    def _compute_drgincome(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算每个DRG的收入贡献

        Args:
            df: 包含 patient_count, weight 的 DataFrame

        Returns:
            添加了 drg_income 列的 DataFrame
        """
        result = df.copy()
        # 收入 = 人次 × 权重 × 单位权重收入
        # unit_weighted_income 已在 data_cleaner 中计算
        if 'unit_weighted_income' in result.columns:
            result['drg_income'] = (
                result['patient_count'] *
                result['weight'] *
                result['unit_weighted_income']
            )
        else:
            # 如果没有预计算，假设单位权重收入为 1（即直接用人次×权重作为相对权重）
            result['drg_income'] = result['patient_count'] * result['weight']
        return result

    def _aggregate_by_drg(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        按DRG汇总数据

        Args:
            df: 单月数据（含 drg_code, patient_count, drg_income）

        Returns:
            按 drg_code 汇总的数据
        """
        return df.groupby('drg_code').agg({
            'patient_count': 'sum',
            'drg_income': 'sum',
            'weight': 'first',  # 同一DRG权重相同
            'unit_weighted_income': 'first'
        }).reset_index()

    def compute_weight_factor(
        self,
        baseline_df: pd.DataFrame,
        current_df: pd.DataFrame
    ) -> Dict[str, float]:
        """
        计算DRG权重变化对收入的贡献

        权重因子衡量：当人次和单位权重收入保持不变，仅DRG权重变化时的收入变化。

        使用 Laspeyres 方法：权重变化的影响
        Weight_Factor = Σ(ΔW × P_B × U_B)

        Args:
            baseline_df: 基准月数据（已合并，含 weight, patient_count, unit_weighted_income）
            current_df: 对比月数据（已合并，含 weight, patient_count, unit_weighted_income）

        Returns:
            权重因子贡献金额（按科室或总体）
        """
        # 按科室和DRG合并两期数据
        merged = baseline_df.merge(
            current_df,
            on=['dept_code', 'drg_code'],
            how='outer',
            suffixes=('_b', '_c')
        ).fillna(0)

        # 计算权重变化量
        merged['delta_w'] = merged['weight_c'] - merged['weight_b']

        # 计算权重因子的贡献
        # = ΔW × P_B × U_B (基准期的单位权重收入)
        merged['weight_factor_contrib'] = (
            merged['delta_w'] *
            merged['patient_count_b'] *
            merged['unit_weighted_income_b']
        )

        # 按科室汇总
        result = merged.groupby('dept_code')['weight_factor_contrib'].sum().to_dict()
        return result

    def compute_volume_factor(
        self,
        baseline_df: pd.DataFrame,
        current_df: pd.DataFrame
    ) -> Dict[str, float]:
        """
        计算服务量（人次）变化对收入的贡献

        服务量因子衡量：当权重和单位权重收入保持不变，仅人次变化时的收入变化。

        使用 Laspeyres 方法：人次变化的影响
        Volume_Factor = Σ(ΔP × W_B × U_B)

        Args:
            baseline_df: 基准月数据（已合并，含 weight, patient_count, unit_weighted_income）
            current_df: 对比月数据（已合并，含 weight, patient_count, unit_weighted_income）

        Returns:
            服务量因子贡献金额（按科室或总体）
        """
        # 按科室和DRG合并两期数据
        merged = baseline_df.merge(
            current_df,
            on=['dept_code', 'drg_code'],
            how='outer',
            suffixes=('_b', '_c')
        ).fillna(0)

        # 计算人次变化量
        merged['delta_p'] = merged['patient_count_c'] - merged['patient_count_b']

        # 计算服务量因子的贡献
        # = ΔP × W_B × U_B (基准期的权重和单位权重收入)
        merged['volume_factor_contrib'] = (
            merged['delta_p'] *
            merged['weight_b'] *
            merged['unit_weighted_income_b']
        )

        # 按科室汇总
        result = merged.groupby('dept_code')['volume_factor_contrib'].sum().to_dict()
        return result

    def compute_mix_factor(
        self,
        baseline_df: pd.DataFrame,
        current_df: pd.DataFrame
    ) -> Dict[str, float]:
        """
        计算病种结构（DRG分布）变化对收入的贡献

        病种结构因子衡量：当权重和人次保持不变，仅单位权重收入（反映病种结构）变化时的收入变化。

        使用混合方法：结构变化的影响
        Mix_Factor = Σ(ΔU × W_B × P_B)

        这里 U 是 unit_weighted_income，反映了病种结构（即不同DRG的分布比例）

        Args:
            baseline_df: 基准月数据（已合并，含 weight, patient_count, unit_weighted_income）
            current_df: 对比月数据（已合并，含 weight, patient_count, unit_weighted_income）

        Returns:
            病种结构因子贡献金额（按科室或总体）
        """
        # 按科室和DRG合并两期数据
        merged = baseline_df.merge(
            current_df,
            on=['dept_code', 'drg_code'],
            how='outer',
            suffixes=('_b', '_c')
        ).fillna(0)

        # 计算单位权重收入变化量（反映病种结构变化）
        merged['delta_u'] = merged['unit_weighted_income_c'] - merged['unit_weighted_income_b']

        # 计算病种结构因子的贡献
        # = ΔU × W_B × P_B (基准期的权重和人次)
        merged['mix_factor_contrib'] = (
            merged['delta_u'] *
            merged['weight_b'] *
            merged['patient_count_b']
        )

        # 按科室汇总
        result = merged.groupby('dept_code')['mix_factor_contrib'].sum().to_dict()
        return result

    def compute_residual(
        self,
        baseline_df: pd.DataFrame,
        current_df: pd.DataFrame,
        weight_factor: Dict[str, float],
        volume_factor: Dict[str, float],
        mix_factor: Dict[str, float]
    ) -> Dict[str, float]:
        """
        计算残差/交互项

        残差 = 总收入变化 - (权重因子 + 服务量因子 + 病种结构因子)
        反映各因素之间的交互作用

        Args:
            baseline_df: 基准月数据
            current_df: 对比月数据
            weight_factor: 权重因子贡献
            volume_factor: 服务量因子贡献
            mix_factor: 病种结构因子贡献

        Returns:
            残差贡献金额（按科室或总体）
        """
        # 计算各科室的总收入
        baseline_total = baseline_df.groupby('dept_code')['income_amount'].sum()
        current_total = current_df.groupby('dept_code')['income_amount'].sum()

        # 确保两期数据都有
        all_depts = set(baseline_total.index) | set(current_total.index)

        residual_factor = {}
        for dept in all_depts:
            b_total = baseline_total.get(dept, 0)
            c_total = current_total.get(dept, 0)
            total_change = c_total - b_total

            w_factor = weight_factor.get(dept, 0)
            v_factor = volume_factor.get(dept, 0)
            m_factor = mix_factor.get(dept, 0)

            # 残差 = 总变化 - 各因子贡献之和
            residual = total_change - (w_factor + v_factor + m_factor)
            residual_factor[dept] = residual

        return residual_factor

    def compute_total_revenue_change(
        self,
        baseline_df: pd.DataFrame,
        current_df: pd.DataFrame
    ) -> Dict[str, Dict[str, float]]:
        """
        计算各科室的总收入变化

        Args:
            baseline_df: 基准月数据
            current_df: 对比月数据

        Returns:
            各科室的收入变化详情
        """
        baseline_total = baseline_df.groupby('dept_code')['income_amount'].sum()
        current_total = current_df.groupby('dept_code')['income_amount'].sum()

        all_depts = set(baseline_total.index) | set(current_total.index)

        result = {}
        for dept in all_depts:
            b_total = baseline_total.get(dept, 0)
            c_total = current_total.get(dept, 0)
            result[dept] = {
                'baseline_income': b_total,
                'current_income': c_total,
                'absolute_change': c_total - b_total,
                'relative_change': (c_total - b_total) / b_total if b_total != 0 else 0
            }

        return result

    def analyze(
        self,
        baseline_df: pd.DataFrame,
        current_df: pd.DataFrame,
        baseline_month: str,
        current_month: str
    ) -> Dict[str, Any]:
        """
        执行完整的归因分析

        Args:
            baseline_df: 基准月数据（已合并，含 weight, patient_count, unit_weighted_income）
            current_df: 对比月数据（已合并，含 weight, patient_count, unit_weighted_income）
            baseline_month: 基准月（如 '202501'）
            current_month: 对比月（如 '202502'）

        Returns:
            归因分析结果字典
        """
        if baseline_df.empty:
            raise AttributionError(f"基准月 {baseline_month} 数据为空")
        if current_df.empty:
            raise AttributionError(f"对比月 {current_month} 数据为空")

        # 确保数据已计算 unit_weighted_income
        if 'unit_weighted_income' not in baseline_df.columns:
            baseline_df = baseline_df.copy()
            baseline_df['unit_weighted_income'] = np.where(
                (baseline_df['patient_count'] > 0) & (baseline_df['weight'] > 0),
                baseline_df['income_amount'] / (baseline_df['patient_count'] * baseline_df['weight']),
                np.nan
            )

        if 'unit_weighted_income' not in current_df.columns:
            current_df = current_df.copy()
            current_df['unit_weighted_income'] = np.where(
                (current_df['patient_count'] > 0) & (current_df['weight'] > 0),
                current_df['income_amount'] / (current_df['patient_count'] * current_df['weight']),
                np.nan
            )

        # 计算各因子
        weight_factor = self.compute_weight_factor(baseline_df, current_df)
        volume_factor = self.compute_volume_factor(baseline_df, current_df)
        mix_factor = self.compute_mix_factor(baseline_df, current_df)
        residual = self.compute_residual(baseline_df, current_df, weight_factor, volume_factor, mix_factor)
        revenue_change = self.compute_total_revenue_change(baseline_df, current_df)

        # 构建结果
        result = {
            'baseline_month': baseline_month,
            'current_month': current_month,
            'departments': {}
        }

        all_depts = set(revenue_change.keys())
        for dept in all_depts:
            dept_name = baseline_df[baseline_df['dept_code'] == dept]['dept_name'].iloc[0] \
                if dept in baseline_df['dept_code'].values \
                else (current_df[current_df['dept_code'] == dept]['dept_name'].iloc[0] if dept in current_df['dept_code'].values else dept)

            rc = revenue_change.get(dept, {})
            wf = weight_factor.get(dept, 0)
            vf = volume_factor.get(dept, 0)
            mf = mix_factor.get(dept, 0)
            res = residual.get(dept, 0)

            # 验证：因子之和应接近总收入变化
            factor_sum = wf + vf + mf + res
            verification = abs(factor_sum - rc.get('absolute_change', 0)) < 0.01

            result['departments'][dept] = {
                'dept_name': dept_name,
                'baseline_income': rc.get('baseline_income', 0),
                'current_income': rc.get('current_income', 0),
                'absolute_change': rc.get('absolute_change', 0),
                'relative_change': rc.get('relative_change', 0),
                'factors': {
                    'weight_factor': wf,  # 权重因子
                    'volume_factor': vf,  # 服务量因子
                    'mix_factor': mf,     # 病种结构因子
                    'residual': res       # 残差
                },
                'factor_sum': factor_sum,
                'verification': verification  # 验证因子之和是否等于总收入变化
            }

        return result

    def get_factor_summary(self, analysis_result: Dict[str, Any]) -> pd.DataFrame:
        """
        将归因结果转换为汇总表格

        Args:
            analysis_result: analyze() 返回的结果

        Returns:
            归因汇总 DataFrame
        """
        rows = []
        for dept_code, dept_data in analysis_result['departments'].items():
            row = {
                'dept_code': dept_code,
                'dept_name': dept_data['dept_name'],
                'baseline_income': dept_data['baseline_income'],
                'current_income': dept_data['current_income'],
                'absolute_change': dept_data['absolute_change'],
                'relative_change': dept_data['relative_change'],
                'weight_factor': dept_data['factors']['weight_factor'],
                'volume_factor': dept_data['factors']['volume_factor'],
                'mix_factor': dept_data['factors']['mix_factor'],
                'residual': dept_data['factors']['residual'],
                'factor_sum': dept_data['factor_sum'],
                'verification': dept_data['verification']
            }
            rows.append(row)

        return pd.DataFrame(rows)

    def get_total_summary(self, analysis_result: Dict[str, Any]) -> Dict[str, float]:
        """
        计算所有科室的合计归因

        Args:
            analysis_result: analyze() 返回的结果

        Returns:
            合计归因数据
        """
        total_baseline = sum(d['baseline_income'] for d in analysis_result['departments'].values())
        total_current = sum(d['current_income'] for d in analysis_result['departments'].values())
        total_change = total_current - total_baseline

        total_wf = sum(d['factors']['weight_factor'] for d in analysis_result['departments'].values())
        total_vf = sum(d['factors']['volume_factor'] for d in analysis_result['departments'].values())
        total_mf = sum(d['factors']['mix_factor'] for d in analysis_result['departments'].values())
        total_res = sum(d['factors']['residual'] for d in analysis_result['departments'].values())

        return {
            'baseline_income': total_baseline,
            'current_income': total_current,
            'absolute_change': total_change,
            'relative_change': total_change / total_baseline if total_baseline != 0 else 0,
            'weight_factor': total_wf,
            'volume_factor': total_vf,
            'mix_factor': total_mf,
            'residual': total_res,
            'factor_sum': total_wf + total_vf + total_mf + total_res
        }

    def analyze_with_regression(
        self,
        baseline_df: pd.DataFrame,
        current_df: pd.DataFrame,
        historical_df: pd.DataFrame,
        baseline_month: str,
        current_month: str
    ) -> Dict[str, Any]:
        """
        使用回归模型进行归因分析（集成回归分解引擎）

        结合因素分解法和多元回归模型，提供更精确的归因结果。
        回归模型用于计算各因子的标准化贡献比例。

        Args:
            baseline_df: 基准月数据（已合并）
            current_df: 对比月数据（已合并）
            historical_df: 历史数据（多个期间，用于训练回归模型）
            baseline_month: 基准月（如 '202501'）
            current_month: 对比月（如 '202502'）

        Returns:
            包含归因结果和回归模型信息的字典
        """
        if not HAS_REGRESSION:
            raise AttributionError(
                "回归分解引擎未安装，无法进行回归归因分析"
            )

        # 首先执行基础的归因分析
        base_result = self.analyze(baseline_df, current_df, baseline_month, current_month)

        # 使用回归分解器
        decomposer = RegressionDecomposer()

        try:
            # 拟合回归模型
            fit_result = decomposer.fit_and_validate(historical_df)

            # 获取因子重要性（标准化系数）
            importance = decomposer.get_feature_importance()

            # 获取分解汇总
            decomposition_df = decomposer.get_decomposition_summary(baseline_df, current_df)

            # 将回归结果集成到基础归因结果中
            base_result['regression_model'] = {
                'r_squared': fit_result['r_squared'],
                'adj_r_squared': fit_result['adj_r_squared'],
                'rmse': fit_result['rmse'],
                'n_observations': fit_result['n_observations']
            }

            base_result['factor_importance'] = importance

            # 更新各科室的归因结果，添加回归分解的因子
            for dept_code in base_result['departments']:
                dept_row = decomposition_df[decomposition_df['dept_code'] == dept_code]
                if not dept_row.empty:
                    row = dept_row.iloc[0]
                    base_result['departments'][dept_code]['regression_factors'] = {
                        'weight_factor': row.get('weight_factor', 0),
                        'volume_factor': row.get('volume_factor', 0),
                        'case_mix_factor': row.get('case_mix_factor', 0),
                        'residual': row.get('residual', 0)
                    }

            base_result['decomposition_table'] = decomposition_df.to_dict('records')

        except RegressionDecomposerError as e:
            # 回归分析失败时，返回基础归因结果
            base_result['regression_error'] = str(e)
            base_result['regression_model'] = None
            base_result['factor_importance'] = None

        return base_result
