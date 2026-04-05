"""
回归分解引擎 - 使用多元回归模型分解科室收入变化

使用 statsmodels 构建多元回归模型，将收入分解为：
1. DRG权重因子贡献
2. 服务量因子贡献
3. 病种结构因子贡献
4. 其他因素（回归残差）
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import warnings

try:
    import statsmodels.api as sm
    from sklearn.preprocessing import StandardScaler
    HAS_STATSMODELS = True
except ImportError:
    HAS_STATSMODELS = False


class RegressionDecomposerError(Exception):
    """回归分解异常"""
    pass


class RegressionDecomposer:
    """
    多元回归分解器类

    使用多元线性回归模型分解科室收入变化：
    Income = β₀ + β₁ × Weight + β₂ × Patient_Count + β₃ × Case_Mix + ε

    其中：
    - Weight: 平均DRG权重（反映病种复杂度）
    - Patient_Count: 服务量（人次）
    - Case_Mix: 病种结构指标（单位权重收入）
    """

    def __init__(self):
        """初始化回归分解器"""
        if not HAS_STATSMODELS:
            warnings.warn(
                "statsmodels 未安装，回归分解功能将不可用。"
                "请运行: pip install statsmodels"
            )
        self.model = None
        self.scaler = StandardScaler() if HAS_STATSMODELS else None
        self.feature_names = ['avg_weight', 'total_patients', 'case_mix']
        self.dept_models: Dict[str, Any] = {}
        self.global_model: Optional[Any] = None

    def _prepare_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        准备回归特征

        Args:
            df: 合并后的 DataFrame（含 dept_code, weight, patient_count, income_amount）

        Returns:
            按科室聚合后的特征 DataFrame
        """
        # 按科室和月份聚合
        agg_df = df.groupby(['dept_code', 'month']).agg({
            'income_amount': 'sum',
            'weight': 'mean',  # 平均权重
            'patient_count': 'sum',  # 总人次
            'drg_code': 'count'  # DRG种类数
        }).reset_index()

        agg_df.columns = ['dept_code', 'month', 'income_amount',
                         'avg_weight', 'total_patients', 'drg_count']

        # 计算单位权重收入（病种结构指标）
        agg_df['case_mix'] = np.where(
            (agg_df['total_patients'] > 0) & (agg_df['avg_weight'] > 0),
            agg_df['income_amount'] / (agg_df['total_patients'] * agg_df['avg_weight']),
            np.nan
        )

        return agg_df

    def decompose_revenue(
        self,
        baseline_df: pd.DataFrame,
        current_df: pd.DataFrame,
        dept_code: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        分解两期数据中的收入变化

        Args:
            baseline_df: 基准月数据
            current_df: 对比月数据
            dept_code: 可选的科室代码，不指定则使用全局模型

        Returns:
            分解结果字典
        """
        if not HAS_STATSMODELS:
            raise RegressionDecomposerError(
                "statsmodels 未安装，无法进行回归分解"
            )

        # 准备特征
        baseline_features = self._prepare_features(baseline_df)
        current_features = self._prepare_features(current_df)

        if dept_code:
            baseline_features = baseline_features[
                baseline_features['dept_code'] == dept_code
            ]
            current_features = current_features[
                current_features['dept_code'] == dept_code
            ]

            if baseline_features.empty or current_features.empty:
                raise RegressionDecomposerError(
                    f"科室 {dept_code} 在两期数据中均无数据"
                )

        # 计算两期的变化量
        b_row = baseline_features.iloc[0]
        c_row = current_features.iloc[0]

        delta_income = c_row['income_amount'] - b_row['income_amount']
        delta_weight = c_row['avg_weight'] - b_row['avg_weight']
        delta_patients = c_row['total_patients'] - b_row['total_patients']
        delta_case_mix = c_row['case_mix'] - b_row['case_mix']

        # 标准化特征
        X = np.array([[
            b_row['avg_weight'],
            b_row['total_patients'],
            b_row['case_mix']
        ]])

        try:
            X_scaled = self.scaler.fit_transform(X)
            X_scaled_with_const = sm.add_constant(X_scaled)
        except Exception:
            # 标准化失败时使用原始值
            X_scaled_with_const = np.column_stack([
                np.ones(1),
                b_row['avg_weight'],
                b_row['total_patients'],
                b_row['case_mix']
            ])

        # 使用全局模型（如果有的话）
        if self.global_model is not None and dept_code is None:
            model = self.global_model
        elif dept_code and dept_code in self.dept_models:
            model = self.dept_models[dept_code]
        else:
            # 需要先调用 fit_and_validate
            raise RegressionDecomposerError(
                "请先调用 fit_and_validate() 训练模型"
            )

        # 获取标准化系数
        if hasattr(model, 'params'):
            # statsmodels OLS
            coefs = model.params
            # 计算各因子贡献
            # 贡献 = 系数 × 变化量（标准化后）
            weight_contrib = coefs[1] * delta_weight if len(coefs) > 1 else 0
            patient_contrib = coefs[2] * delta_patients if len(coefs) > 2 else 0
            case_mix_contrib = coefs[3] * delta_case_mix if len(coefs) > 3 else 0
        else:
            weight_contrib = 0
            patient_contrib = 0
            case_mix_contrib = 0

        # 残差作为"其他因素"
        residual = delta_income - (weight_contrib + patient_contrib + case_mix_contrib)

        return {
            'dept_code': dept_code or 'ALL',
            'baseline_income': b_row['income_amount'],
            'current_income': c_row['income_amount'],
            'absolute_change': delta_income,
            'relative_change': delta_income / b_row['income_amount'] if b_row['income_amount'] != 0 else 0,
            'factors': {
                'weight_factor': float(weight_contrib),
                'volume_factor': float(patient_contrib),
                'case_mix_factor': float(case_mix_contrib),
                'residual': float(residual)
            },
            'feature_changes': {
                'avg_weight': float(delta_weight),
                'total_patients': float(delta_patients),
                'case_mix': float(delta_case_mix)
            },
            'model_r_squared': float(model.rsquared) if hasattr(model, 'rsquared') else None
        }

    def fit_and_validate(
        self,
        df: pd.DataFrame,
        min_periods: int = 2
    ) -> Dict[str, Any]:
        """
        用历史数据拟合回归模型并输出拟合度

        模型：Income = β₀ + β₁ × Weight + β₂ × Patient_Count + β₃ × Case_Mix + ε

        Args:
            df: 合并后的 DataFrame（多个月份的数据用于训练）
            min_periods: 最少需要的月份数

        Returns:
            模型拟合结果和验证指标
        """
        if not HAS_STATSMODELS:
            raise RegressionDecomposerError(
                "statsmodels 未安装，无法进行回归拟合"
            )

        # 准备特征数据
        features_df = self._prepare_features(df)

        # 检查数据量
        if len(features_df) < min_periods:
            raise RegressionDecomposerError(
                f"数据点不足：需要至少 {min_periods} 个数据点，当前只有 {len(features_df)} 个"
            )

        # 删除含缺失值的行
        features_df = features_df.dropna(subset=['case_mix', 'avg_weight', 'total_patients'])

        if len(features_df) < min_periods:
            raise RegressionDecomposerError("有效数据点不足")

        # 准备自变量和因变量
        X = features_df[['avg_weight', 'total_patients', 'case_mix']].values
        y = features_df['income_amount'].values

        # 标准化
        X_scaled = self.scaler.fit_transform(X)

        # 添加常数项
        X_with_const = sm.add_constant(X_scaled)

        # 拟合全局模型
        try:
            self.global_model = sm.OLS(y, X_with_const).fit()
        except Exception as e:
            raise RegressionDecomposerError(f"模型拟合失败: {str(e)}")

        # 按科室拟合模型
        for dept in features_df['dept_code'].unique():
            dept_data = features_df[features_df['dept_code'] == dept]

            if len(dept_data) >= min_periods:
                X_dept = dept_data[['avg_weight', 'total_patients', 'case_mix']].values
                y_dept = dept_data['income_amount'].values

                X_dept_scaled = self.scaler.fit_transform(X_dept)
                X_dept_with_const = sm.add_constant(X_dept_scaled)

                try:
                    self.dept_models[dept] = sm.OLS(y_dept, X_dept_with_const).fit()
                except Exception:
                    # 单科室数据不足，跳过
                    pass

        # 计算拟合指标
        r_squared = self.global_model.rsquared
        adj_r_squared = self.global_model.rsquared_adj

        # 逐点预测并计算误差
        y_pred = self.global_model.predict(X_with_const)
        residuals = y - y_pred
        rmse = np.sqrt(np.mean(residuals ** 2))
        mae = np.mean(np.abs(residuals))

        # 标准化系数（用于比较各因子重要性）
        standardized_coefs = self.global_model.params[1:]  # 排除常数项

        return {
            'r_squared': float(r_squared),
            'adj_r_squared': float(adj_r_squared),
            'rmse': float(rmse),
            'mae': float(mae),
            'n_observations': len(features_df),
            'standardized_coefficients': {
                'avg_weight': float(standardized_coefs[0]) if len(standardized_coefs) > 0 else 0,
                'total_patients': float(standardized_coefs[1]) if len(standardized_coefs) > 1 else 0,
                'case_mix': float(standardized_coefs[2]) if len(standardized_coefs) > 2 else 0
            },
            'coefficients': {
                name: float(val) for name, val in zip(
                    ['intercept', 'avg_weight', 'total_patients', 'case_mix'],
                    self.global_model.params
                )
            },
            'dept_models_count': len(self.dept_models)
        }

    def get_decomposition_summary(
        self,
        baseline_df: pd.DataFrame,
        current_df: pd.DataFrame,
        dept_codes: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """
        获取多个科室的分解汇总表

        Args:
            baseline_df: 基准月数据
            current_df: 对比月数据
            dept_codes: 可选的科室代码列表

        Returns:
            分解结果 DataFrame
        """
        if dept_codes is None:
            # 获取所有科室
            dept_codes = list(set(
                baseline_df['dept_code'].tolist() +
                current_df['dept_code'].tolist()
            ))

        rows = []
        for dept in dept_codes:
            try:
                result = self.decompose_revenue(baseline_df, current_df, dept)
                row = {
                    'dept_code': dept,
                    'baseline_income': result['baseline_income'],
                    'current_income': result['current_income'],
                    'absolute_change': result['absolute_change'],
                    'relative_change': result['relative_change'],
                    'weight_factor': result['factors']['weight_factor'],
                    'volume_factor': result['factors']['volume_factor'],
                    'case_mix_factor': result['factors']['case_mix_factor'],
                    'residual': result['factors']['residual']
                }
                rows.append(row)
            except Exception:
                # 跳过有问题的科室
                pass

        return pd.DataFrame(rows)

    def get_feature_importance(self) -> Dict[str, float]:
        """
        获取各因子的重要性（标准化系数绝对值）

        Returns:
            各因子重要性字典
        """
        if self.global_model is None:
            raise RegressionDecomposerError("模型尚未训练，请先调用 fit_and_validate()")

        standardized_coefs = self.global_model.params[1:]  # 排除常数项
        total = np.sum(np.abs(standardized_coefs))

        if total == 0:
            return {
                'avg_weight': 0.33,
                'total_patients': 0.33,
                'case_mix': 0.33
            }

        return {
            'avg_weight': float(np.abs(standardized_coefs[0]) / total),
            'total_patients': float(np.abs(standardized_coefs[1]) / total),
            'case_mix': float(np.abs(standardized_coefs[2]) / total)
        }
