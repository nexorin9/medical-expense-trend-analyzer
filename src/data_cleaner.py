"""
数据清洗与合并模块 - 清洗收入数据、合并多表、选取期间对比
"""

import pandas as pd
import numpy as np
from typing import Optional, Tuple, List


class DataCleanerError(Exception):
    """数据清洗异常"""
    pass


class DataCleaner:
    """数据清洗与合并类"""

    def __init__(self):
        """初始化数据清洗器"""
        pass

    def clean_income_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        清洗收入数据

        处理内容：
        - 金额格式转换（确保为数值类型）
        - 异常值标记（负数、零值、极端值）
        - 数据类型规范化

        Args:
            df: 原始收入数据 DataFrame

        Returns:
            清洗后的 DataFrame，新增 is_anomaly 列标记异常行

        Raises:
            DataCleanerError: 数据清洗失败
        """
        if df is None or df.empty:
            raise DataCleanerError("收入数据为空")

        # 复制数据避免修改原数据
        cleaned = df.copy()

        # 确保 month 为字符串格式（用于后续对比）
        cleaned['month'] = cleaned['month'].astype(str)

        # 金额格式转换：确保 income_amount 为数值类型
        if cleaned['income_amount'].dtype == 'object':
            # 移除可能的货币符号和千分位分隔符
            cleaned['income_amount'] = (
                cleaned['income_amount']
                .astype(str)
                .str.replace(r'[¥$,]', '', regex=True)
                .str.strip()
            )
            cleaned['income_amount'] = pd.to_numeric(cleaned['income_amount'], errors='coerce')

        # 人次格式转换：确保 patient_count 为数值类型
        if cleaned['patient_count'].dtype == 'object':
            cleaned['patient_count'] = pd.to_numeric(cleaned['patient_count'], errors='coerce')

        # 异常值标记
        anomalies = []
        for idx, row in cleaned.iterrows():
            flags = []

            # 检查收入金额异常
            if row['income_amount'] < 0:
                flags.append('负收入')
            elif row['income_amount'] == 0:
                flags.append('零收入')

            # 检查人次异常
            if row['patient_count'] < 0:
                flags.append('负人次')
            elif row['patient_count'] == 0:
                flags.append('零人次')

            # 检查极端值：收入/人次比率异常（单价过高或过低）
            if row['patient_count'] > 0:
                unit_price = row['income_amount'] / row['patient_count']
                # 合理单价范围：100 ~ 500000 元/人次
                if unit_price < 100 or unit_price > 500000:
                    flags.append('单价异常')

            anomalies.append('; '.join(flags) if flags else None)

        cleaned['is_anomaly'] = anomalies

        # 记录异常信息
        anomaly_count = cleaned['is_anomaly'].notna().sum()
        if anomaly_count > 0:
            print(f"[WARNING] 发现 {anomaly_count} 条异常数据")

        return cleaned

    def merge_data(
        self,
        income_df: pd.DataFrame,
        drg_df: pd.DataFrame,
        dept_df: pd.DataFrame
    ) -> pd.DataFrame:
        """
        合并收入表、DRG权重表、科室信息表

        合并策略：
        - 收入表 LEFT JOIN DRG表（按 drg_code）
        - 结果 LEFT JOIN 科室信息表（按 dept_code）

        Args:
            income_df: 收入数据 DataFrame
            drg_df: DRG权重 DataFrame
            dept_df: 科室信息 DataFrame

        Returns:
            合并后的 DataFrame

        Raises:
            DataCleanerError: 合并失败
        """
        if income_df is None or income_df.empty:
            raise DataCleanerError("收入数据为空")
        if drg_df is None or drg_df.empty:
            raise DataCleanerError("DRG权重数据为空")
        if dept_df is None or dept_df.empty:
            raise DataCleanerError("科室信息数据为空")

        # 第一步：合并收入表和DRG权重表
        merged = income_df.merge(
            drg_df,
            on='drg_code',
            how='left'
        )

        # 检查DRG匹配率
        unmatched_drg = merged['drg_name'].isna().sum()
        if unmatched_drg > 0:
            print(f"[WARNING] 有 {unmatched_drg} 条收入记录未匹配到DRG权重")

        # 第二步：合并科室信息表
        merged = merged.merge(
            dept_df[['dept_code', 'dept_type']],
            on='dept_code',
            how='left'
        )

        # 检查科室匹配率
        unmatched_dept = merged['dept_type'].isna().sum()
        if unmatched_dept > 0:
            print(f"[WARNING] 有 {unmatched_dept} 条收入记录未匹配到科室信息")

        # 计算单位权重收入（收入/（人次*权重）），用于后续分析
        merged['unit_weighted_income'] = np.where(
            (merged['patient_count'] > 0) & (merged['weight'] > 0),
            merged['income_amount'] / (merged['patient_count'] * merged['weight']),
            np.nan
        )

        return merged

    def get_period_comparison(
        self,
        merged_df: pd.DataFrame,
        baseline_month: str,
        current_month: str,
        dept_codes: Optional[List[str]] = None
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        选取两个月份数据进行对比分析

        Args:
            merged_df: 合并后的 DataFrame
            baseline_month: 基准月份（如 '202501'）
            current_month: 对比月份（如 '202502'）
            dept_codes: 可选的科室代码列表，筛选特定科室

        Returns:
            (基准月数据, 对比月数据) 元组

        Raises:
            DataCleanerError: 指定月份数据不存在
        """
        if merged_df is None or merged_df.empty:
            raise DataCleanerError("合并数据为空")

        # 确保 month 为字符串进行比对
        merged_df = merged_df.copy()
        merged_df['month'] = merged_df['month'].astype(str)

        # 筛选基准月数据
        baseline = merged_df[merged_df['month'] == baseline_month].copy()
        if baseline.empty:
            raise DataCleanerError(f"基准月份 {baseline_month} 数据不存在")

        # 筛选对比月数据
        current = merged_df[merged_df['month'] == current_month].copy()
        if current.empty:
            raise DataCleanerError(f"对比月份 {current_month} 数据不存在")

        # 筛选特定科室（如果指定）
        if dept_codes is not None and len(dept_codes) > 0:
            baseline = baseline[baseline['dept_code'].isin(dept_codes)]
            current = current[current['dept_code'].isin(dept_codes)]

            if baseline.empty:
                raise DataCleanerError(f"基准月份 {baseline_month} 中指定科室无数据")
            if current.empty:
                raise DataCleanerError(f"对比月份 {current_month} 中指定科室无数据")

        return baseline, current

    def get_monthly_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        获取月度汇总数据

        Args:
            df: 合并后的 DataFrame

        Returns:
            按科室和月份汇总的数据
        """
        if df is None or df.empty:
            raise DataCleanerError("数据为空")

        summary = df.groupby(['dept_code', 'dept_name', 'month']).agg({
            'patient_count': 'sum',
            'income_amount': 'sum'
        }).reset_index()

        return summary

    def get_dept_list(self, df: pd.DataFrame) -> List[dict]:
        """
        获取科室列表

        Args:
            df: 合并后的 DataFrame 或科室信息 DataFrame

        Returns:
            科室信息字典列表
        """
        if df is None or df.empty:
            return []

        if 'dept_type' in df.columns:
            # 使用去重的科室信息
            dept_info = df[['dept_code', 'dept_name', 'dept_type']].drop_duplicates()
        else:
            # 从收入数据中提取科室信息
            dept_info = df[['dept_code', 'dept_name']].drop_duplicates()
            dept_info['dept_type'] = '未知'

        return dept_info.to_dict('records')

    def get_available_months(self, df: pd.DataFrame) -> List[str]:
        """
        获取数据中所有可用的月份

        Args:
            df: 合并后的 DataFrame 或收入数据 DataFrame

        Returns:
            月份字符串列表（按时间排序）
        """
        if df is None or df.empty:
            return []

        months = df['month'].astype(str).unique().tolist()
        return sorted(months)