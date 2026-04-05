"""
数据加载模块 - 加载科室收入、DRG权重、科室信息数据
"""

import pandas as pd
from pathlib import Path
from typing import Optional, Tuple


class DataValidationError(Exception):
    """数据校验异常"""
    pass


class DataLoader:
    """数据加载器类"""

    # 期望的列名
    INCOME_COLUMNS = ['dept_code', 'dept_name', 'month', 'drg_code', 'patient_count', 'income_amount']
    DRG_COLUMNS = ['drg_code', 'drg_name', 'mdc', 'weight']
    DEPT_COLUMNS = ['dept_code', 'dept_name', 'dept_type']

    def __init__(self, data_dir: Optional[str] = None):
        """
        初始化数据加载器

        Args:
            data_dir: 数据目录路径，默认为项目根目录下的 data/ 目录
        """
        if data_dir is None:
            self.data_dir = Path(__file__).parent.parent / "data"
        else:
            self.data_dir = Path(data_dir)

    def _validate_columns(self, df: pd.DataFrame, expected_columns: list, file_name: str) -> None:
        """
        校验 DataFrame 列名是否与期望列名匹配

        Args:
            df: 待校验的 DataFrame
            expected_columns: 期望的列名列表
            file_name: 文件名（用于错误信息）

        Raises:
            DataValidationError: 列名不匹配时抛出
        """
        missing_cols = set(expected_columns) - set(df.columns)
        extra_cols = set(df.columns) - set(expected_columns)

        if missing_cols:
            raise DataValidationError(
                f"{file_name}: 缺少必需列 {missing_cols}"
            )
        if extra_cols:
            raise DataValidationError(
                f"{file_name}: 存在未识别的列 {extra_cols}"
            )

    def _check_missing_values(self, df: pd.DataFrame, file_name: str) -> dict:
        """
        检查缺失值并返回报告

        Args:
            df: 待检查的 DataFrame
            file_name: 文件名（用于日志）

        Returns:
            包含缺失值信息的字典
        """
        missing_info = {}
        for col in df.columns:
            missing_count = df[col].isna().sum()
            if missing_count > 0:
                missing_info[col] = missing_count

        if missing_info:
            print(f"[WARNING] {file_name} 存在缺失值: {missing_info}")

        return missing_info

    def _validate_types(self, df: pd.DataFrame, type_specs: dict, file_name: str) -> None:
        """
        校验数据类型

        Args:
            df: 待校验的 DataFrame
            type_specs: 列名到期望类型的映射
            file_name: 文件名
        """
        for col, expected_type in type_specs.items():
            if col in df.columns and not df[col].dtype == expected_type:
                raise DataValidationError(
                    f"{file_name}: 列 {col} 类型错误，期望 {expected_type}，实际 {df[col].dtype}"
                )

    def load_income_data(self, file_path: Optional[str] = None) -> pd.DataFrame:
        """
        加载科室收入数据

        Args:
            file_path: CSV文件路径，默认为 data/income_data.csv

        Returns:
            收入数据 DataFrame

        Raises:
            FileNotFoundError: 文件不存在
            DataValidationError: 数据校验失败
        """
        if file_path is None:
            file_path = self.data_dir / "income_data.csv"
        else:
            file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"收入数据文件不存在: {file_path}")

        df = pd.read_csv(file_path)

        # 校验列名
        self._validate_columns(df, self.INCOME_COLUMNS, "income_data.csv")

        # 校验数据类型
        type_specs = {
            'dept_code': 'object',
            'dept_name': 'object',
            'month': 'int64',
            'drg_code': 'object',
            'patient_count': 'int64',
            'income_amount': 'int64'
        }
        self._validate_types(df, type_specs, "income_data.csv")

        # 检查缺失值
        self._check_missing_values(df, "income_data.csv")

        return df

    def load_drg_weights(self, file_path: Optional[str] = None) -> pd.DataFrame:
        """
        加载 DRG 权重数据

        Args:
            file_path: CSV文件路径，默认为 data/drg_weights.csv

        Returns:
            DRG权重数据 DataFrame

        Raises:
            FileNotFoundError: 文件不存在
            DataValidationError: 数据校验失败
        """
        if file_path is None:
            file_path = self.data_dir / "drg_weights.csv"
        else:
            file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"DRG权重文件不存在: {file_path}")

        df = pd.read_csv(file_path)

        # 校验列名
        self._validate_columns(df, self.DRG_COLUMNS, "drg_weights.csv")

        # 校验数据类型
        type_specs = {
            'drg_code': 'object',
            'drg_name': 'object',
            'mdc': 'object',
            'weight': 'float64'
        }
        self._validate_types(df, type_specs, "drg_weights.csv")

        # 检查缺失值
        self._check_missing_values(df, "drg_weights.csv")

        # 校验权重值范围
        if (df['weight'] <= 0).any():
            raise DataValidationError("DRG权重值必须大于0")

        return df

    def load_dept_info(self, file_path: Optional[str] = None) -> pd.DataFrame:
        """
        加载科室信息数据

        Args:
            file_path: CSV文件路径，默认为 data/dept_info.csv

        Returns:
            科室信息数据 DataFrame

        Raises:
            FileNotFoundError: 文件不存在
            DataValidationError: 数据校验失败
        """
        if file_path is None:
            file_path = self.data_dir / "dept_info.csv"
        else:
            file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"科室信息文件不存在: {file_path}")

        df = pd.read_csv(file_path)

        # 校验列名
        self._validate_columns(df, self.DEPT_COLUMNS, "dept_info.csv")

        # 校验数据类型
        type_specs = {
            'dept_code': 'object',
            'dept_name': 'object',
            'dept_type': 'object'
        }
        self._validate_types(df, type_specs, "dept_info.csv")

        # 检查缺失值
        self._check_missing_values(df, "dept_info.csv")

        return df

    def load_all(self) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        加载所有数据文件

        Returns:
            (收入数据, DRG权重数据, 科室信息数据) 元组

        Raises:
            FileNotFoundError: 任何文件不存在
            DataValidationError: 任何数据校验失败
        """
        income_df = self.load_income_data()
        drg_df = self.load_drg_weights()
        dept_df = self.load_dept_info()

        return income_df, drg_df, dept_df
