"""
MedicalExpenseTrendAnalyzer - 科室医疗收入归因分析器

将科室月度收入变化分解为DRG权重因子、服务量因子、病种结构因子，
输出归因台账（Ledger），供院长办和财务精准管理决策。
"""

from src.data_loader import DataLoader, DataValidationError
from src.data_cleaner import DataCleaner, DataCleanerError
from src.attribution_engine import AttributionEngine, AttributionError
from src.regression_engine import RegressionDecomposer, RegressionDecomposerError
from src.residual_diagnostics import ResidualDiagnostics, ResidualDiagnosticsError
from src.exporter import ExcelExporter, ExcelExporterError
from src.config import Config, ConfigError, get_config

__version__ = "0.1.0"

__all__ = [
    "DataLoader",
    "DataValidationError",
    "DataCleaner",
    "DataCleanerError",
    "AttributionEngine",
    "AttributionError",
    "RegressionDecomposer",
    "RegressionDecomposerError",
    "ResidualDiagnostics",
    "ResidualDiagnosticsError",
    "ExcelExporter",
    "ExcelExporterError",
    "Config",
    "ConfigError",
    "get_config"
]
