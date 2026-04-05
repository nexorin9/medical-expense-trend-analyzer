"""
残差诊断模块 - 计算和分析归因分析的残差

提供回归残差计算、残差分布可视化、异常值识别和残差诊断台账输出功能。
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
import warnings

try:
    import matplotlib
    matplotlib.use('Agg')  # 非交互式后端，避免在无显示环境报错
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


class ResidualDiagnosticsError(Exception):
    """残差诊断异常"""
    pass


class ResidualDiagnostics:
    """
    残差诊断器类

    用于：
    1. 计算归因分析中的残差（回归残差）
    2. 生成残差分布图
    3. 识别异常值（残差超过 2σ 的科室月份组合）
    4. 输出残差诊断台账
    """

    def __init__(self):
        """初始化残差诊断器"""
        self.residuals_df: Optional[pd.DataFrame] = None
        self.std_dev: Optional[float] = None
        self.mean: Optional[float] = None
        self.outliers: Optional[pd.DataFrame] = None

    def compute_residuals(
        self,
        baseline_df: pd.DataFrame,
        current_df: pd.DataFrame,
        attribution_result: Dict[str, Any]
    ) -> pd.DataFrame:
        """
        计算回归残差

        残差 = 实际收入变化 - 因子预测收入变化
        即实际总收入变化与 DRG权重因子+服务量因子+病种结构因子 合计之间的差值。

        Args:
            baseline_df: 基准月数据
            current_df: 对比月数据
            attribution_result: 归因分析结果

        Returns:
            包含残差信息的 DataFrame
        """
        if baseline_df.empty or current_df.empty:
            raise ResidualDiagnosticsError("基准月或对比月数据为空")

        rows = []

        for dept_code, dept_data in attribution_result.get('departments', {}).items():
            factors = dept_data.get('factors', {})
            baseline_income = dept_data.get('baseline_income', 0)
            current_income = dept_data.get('current_income', 0)
            actual_change = dept_data.get('absolute_change', 0)

            # 计算因子预测值
            weight_factor = factors.get('weight_factor', 0)
            volume_factor = factors.get('volume_factor', 0)
            mix_factor = factors.get('mix_factor', 0)
            predicted_change = weight_factor + volume_factor + mix_factor

            # 残差 = 实际变化 - 预测变化
            residual = actual_change - predicted_change

            # 获取该科室在两期数据中的详细信息
            baseline_dept = baseline_df[baseline_df['dept_code'] == dept_code] if not baseline_df.empty else pd.DataFrame()
            current_dept = current_df[current_df['dept_code'] == dept_code] if not current_df.empty else pd.DataFrame()

            baseline_patients = baseline_dept['patient_count'].sum() if not baseline_dept.empty else 0
            current_patients = current_dept['patient_count'].sum() if not current_dept.empty else 0
            baseline_avg_weight = baseline_dept['weight'].mean() if not baseline_dept.empty else 0
            current_avg_weight = current_dept['weight'].mean() if not current_dept.empty else 0

            rows.append({
                'dept_code': dept_code,
                'dept_name': dept_data.get('dept_name', dept_code),
                'baseline_month': attribution_result.get('baseline_month', ''),
                'current_month': attribution_result.get('current_month', ''),
                'baseline_income': baseline_income,
                'current_income': current_income,
                'actual_change': actual_change,
                'predicted_change': predicted_change,
                'residual': residual,
                'baseline_patients': baseline_patients,
                'current_patients': current_patients,
                'patient_change': current_patients - baseline_patients,
                'baseline_avg_weight': baseline_avg_weight,
                'current_avg_weight': current_avg_weight,
                'weight_change': current_avg_weight - baseline_avg_weight,
                'residual_pct': (residual / actual_change * 100) if actual_change != 0 else 0
            })

        self.residuals_df = pd.DataFrame(rows)

        # 计算整体统计量
        if not self.residuals_df.empty:
            self.mean = self.residuals_df['residual'].mean()
            self.std_dev = self.residuals_df['residual'].std()

        return self.residuals_df

    def plot_residuals(
        self,
        output_path: Optional[str] = None,
        figsize: Tuple[int, int] = (12, 8)
    ) -> Optional[bytes]:
        """
        生成残差分布图

        生成包含以下内容的组合图：
        1. 残差直方图
        2. 残差与预测值散点图
        3. 各科室残差柱状图

        Args:
            output_path: 可选的输出文件路径（如 .png）
            figsize: 图形尺寸

        Returns:
            如果 output_path 为 None，返回 PNG 图像的字节数据
        """
        if not HAS_MATPLOTLIB:
            warnings.warn("matplotlib 未安装，无法生成残差分布图")
            return None

        if self.residuals_df is None or self.residuals_df.empty:
            raise ResidualDiagnosticsError("请先调用 compute_residuals() 计算残差")

        fig, axes = plt.subplots(2, 2, figsize=figsize)
        fig.suptitle('残差诊断分析', fontsize=14, fontweight='bold')

        # 1. 残差直方图
        ax1 = axes[0, 0]
        residuals = self.residuals_df['residual'].values
        ax1.hist(residuals, bins=min(10, len(residuals)), edgecolor='black', alpha=0.7, color='steelblue')
        ax1.axvline(x=0, color='red', linestyle='--', linewidth=1.5, label='Zero')
        if self.mean is not None and self.std_dev is not None:
            ax1.axvline(x=self.mean, color='green', linestyle='-', linewidth=1.5, label=f'Mean: {self.mean:.2f}')
            ax1.axvline(x=self.mean + 2 * self.std_dev, color='orange', linestyle='--', linewidth=1, label=f'+2σ: {self.mean + 2 * self.std_dev:.2f}')
            ax1.axvline(x=self.mean - 2 * self.std_dev, color='orange', linestyle='--', linewidth=1, label=f'-2σ: {self.mean - 2 * self.std_dev:.2f}')
        ax1.set_xlabel('残差值（元）')
        ax1.set_ylabel('频数')
        ax1.set_title('残差分布直方图')
        ax1.legend(fontsize=8)

        # 2. 残差与实际变化散点图
        ax2 = axes[0, 1]
        actual = self.residuals_df['actual_change'].values
        ax2.scatter(actual, residuals, alpha=0.6, edgecolor='black', s=60, c='steelblue')
        ax2.axhline(y=0, color='red', linestyle='--', linewidth=1)
        if self.mean is not None and self.std_dev is not None:
            ax2.axhline(y=self.mean + 2 * self.std_dev, color='orange', linestyle='--', linewidth=1)
            ax2.axhline(y=self.mean - 2 * self.std_dev, color='orange', linestyle='--', linewidth=1)
        ax2.set_xlabel('实际收入变化（元）')
        ax2.set_ylabel('残差（元）')
        ax2.set_title('残差 vs 实际变化')

        # 3. 各科室残差柱状图
        ax3 = axes[1, 0]
        dept_labels = self.residuals_df['dept_code'].values
        colors = ['red' if r > 0 else 'blue' for r in residuals]
        bars = ax3.bar(range(len(dept_labels)), residuals, color=colors, alpha=0.7, edgecolor='black')
        ax3.set_xticks(range(len(dept_labels)))
        ax3.set_xticklabels(dept_labels, rotation=45, ha='right', fontsize=8)
        ax3.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
        if self.mean is not None and self.std_dev is not None:
            ax3.axhline(y=self.mean + 2 * self.std_dev, color='orange', linestyle='--', linewidth=1)
            ax3.axhline(y=self.mean - 2 * self.std_dev, color='orange', linestyle='--', linewidth=1)
        ax3.set_xlabel('科室')
        ax3.set_ylabel('残差（元）')
        ax3.set_title('各科室残差分布')

        # 4. 残差百分比（相对大小）
        ax4 = axes[1, 1]
        residual_pct = self.residuals_df['residual_pct'].values
        colors_pct = ['red' if p > 0 else 'blue' for p in residual_pct]
        bars = ax4.bar(range(len(dept_labels)), residual_pct, color=colors_pct, alpha=0.7, edgecolor='black')
        ax4.set_xticks(range(len(dept_labels)))
        ax4.set_xticklabels(dept_labels, rotation=45, ha='right', fontsize=8)
        ax4.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
        ax4.set_xlabel('科室')
        ax4.set_ylabel('残差占比（%）')
        ax4.set_title('残差占总变化百分比')

        plt.tight_layout()

        if output_path:
            plt.savefig(output_path, dpi=150, bbox_inches='tight')
            plt.close()
            return None
        else:
            from io import BytesIO
            buf = BytesIO()
            plt.savefig(buf, format='png', dpi=150, bbox_inches='tight')
            plt.close()
            buf.seek(0)
            return buf.read()

    def identify_outliers(
        self,
        threshold_sigma: float = 2.0
    ) -> pd.DataFrame:
        """
        标记残差超过指定阈值（单位：标准差）的科室月份组合

        Args:
            threshold_sigma: 阈值（单位：标准差），默认 2.0 表示超过 2σ 的点

        Returns:
            异常值 DataFrame，包含超过阈值的科室月份组合
        """
        if self.residuals_df is None or self.residuals_df.empty:
            raise ResidualDiagnosticsError("请先调用 compute_residuals() 计算残差")

        if self.mean is None or self.std_dev is None or self.std_dev == 0:
            # 无法计算标准差，返回空
            self.outliers = pd.DataFrame()
            return self.outliers

        # 计算每个点的 Z-score
        self.residuals_df = self.residuals_df.copy()
        self.residuals_df['z_score'] = (
            (self.residuals_df['residual'] - self.mean) / self.std_dev
        )

        # 标记异常值
        self.residuals_df['is_outlier'] = (
            np.abs(self.residuals_df['z_score']) > threshold_sigma
        )

        # 筛选异常值
        self.outliers = self.residuals_df[self.residuals_df['is_outlier']].copy()

        return self.outliers

    def get_residual_ledger(
        self,
        include_outliers_only: bool = False
    ) -> pd.DataFrame:
        """
        生成残差诊断台账

        Args:
            include_outliers_only: 是否仅包含异常值

        Returns:
            残差诊断台账 DataFrame
        """
        if self.residuals_df is None or self.residuals_df.empty:
            raise ResidualDiagnosticsError("请先调用 compute_residuals() 计算残差")

        ledger_df = self.residuals_df.copy()

        # 选择台账列
        ledger_columns = [
            'dept_code',
            'dept_name',
            'baseline_month',
            'current_month',
            'baseline_income',
            'current_income',
            'actual_change',
            'predicted_change',
            'residual',
            'baseline_patients',
            'current_patients',
            'patient_change',
            'baseline_avg_weight',
            'current_avg_weight',
            'weight_change',
            'residual_pct'
        ]

        # 如果已计算异常值，添加相关列
        if 'z_score' in ledger_df.columns:
            ledger_columns.extend(['z_score', 'is_outlier'])
            ledger_df['z_score'] = ledger_df['z_score'].round(3)

        ledger_df['residual_pct'] = ledger_df['residual_pct'].round(2)

        # 筛选异常值
        if include_outliers_only and 'is_outlier' in ledger_df.columns:
            ledger_df = ledger_df[ledger_df['is_outlier']]

        return ledger_df[ledger_columns]

    def get_summary_statistics(self) -> Dict[str, Any]:
        """
        获取残差汇总统计

        Returns:
            包含统计信息的字典
        """
        if self.residuals_df is None or self.residuals_df.empty:
            raise ResidualDiagnosticsError("请先调用 compute_residuals() 计算残差")

        residuals = self.residuals_df['residual']
        outliers_count = (
            self.residuals_df['is_outlier'].sum()
            if 'is_outlier' in self.residuals_df.columns
            else 0
        )

        summary = {
            'count': len(residuals),
            'mean': float(residuals.mean()) if len(residuals) > 0 else 0,
            'std': float(residuals.std()) if len(residuals) > 1 else 0,
            'min': float(residuals.min()),
            'max': float(residuals.max()),
            'median': float(residuals.median()),
            'outliers_count': int(outliers_count),
            'outliers_pct': float(outliers_count / len(residuals) * 100) if len(residuals) > 0 else 0
        }

        return summary

    def to_dict(self) -> List[Dict[str, Any]]:
        """
        将残差结果转换为字典列表（供 Web API 使用）

        Returns:
            残差结果字典列表
        """
        if self.residuals_df is None or self.residuals_df.empty:
            raise ResidualDiagnosticsError("请先调用 compute_residuals() 计算残差")

        return self.residuals_df.to_dict('records')

    def to_csv(self, filepath: str) -> None:
        """
        将残差诊断结果导出为 CSV

        Args:
            filepath: 导出文件路径
        """
        if self.residuals_df is None or self.residuals_df.empty:
            raise ResidualDiagnosticsError("请先调用 compute_residuals() 计算残差")

        self.residuals_df.to_csv(filepath, index=False, encoding='utf-8-sig')
