"""
配置管理模块 - 科室医疗收入归因分析器

支持从 .env 文件和 config.json 读取配置。
"""

import os
import json
from pathlib import Path
from typing import Optional, Dict, Any, List


class ConfigError(Exception):
    """配置异常"""
    pass


class Config:
    """
    配置管理类

    支持配置来源（优先级从高到低）：
    1. 环境变量
    2. .env 文件
    3. config.json 文件
    4. 默认值

    配置项：
    - DATA_DIR: 数据目录路径
    - DEFAULT_PERIODS: 默认基准月份数量
    - FLASK_HOST: Flask 服务监听地址
    - FLASK_PORT: Flask 服务监听端口
    - FLASK_DEBUG: Flask 调试模式
    - LOG_LEVEL: 日志级别
    - LOG_DIR: 日志目录
    """

    _instance: Optional['Config'] = None
    _initialized: bool = False

    def __new__(cls, *args, **kwargs):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, config_path: Optional[Path] = None):
        """
        初始化配置

        Args:
            config_path: config.json 文件路径（可选）
        """
        if self._initialized:
            return

        self._initialized = True
        self._config_path = config_path
        self._config_data: Dict[str, Any] = {}
        self._env_loaded = False

        # 项目根目录
        self._project_root = Path(__file__).parent.parent

        # 加载配置
        self._load_config()

    def _load_config(self):
        """加载所有配置源"""
        # 1. 加载 .env 文件（如果存在）
        self._load_dotenv()

        # 2. 加载 config.json（如果存在）
        self._load_config_json()

    def _load_dotenv(self):
        """从 .env 文件加载环境变量"""
        try:
            from dotenv import load_dotenv
            # 尝试多个可能的 .env 位置
            env_paths = [
                self._project_root / ".env",
                self._project_root / "config" / ".env",
            ]
            for env_path in env_paths:
                if env_path.exists():
                    load_dotenv(env_path)
                    self._env_loaded = True
                    break
        except ImportError:
            # python-dotenv 未安装，忽略
            pass

    def _load_config_json(self):
        """从 config.json 加载配置"""
        config_paths = [
            self._project_root / "config.json",
            self._project_root / "config" / "config.json",
            self._project_root / "config.json.example",
        ]

        for config_path in config_paths:
            if config_path.exists() and config_path != self._config_path:
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        self._config_data = json.load(f)
                    break
                except (json.JSONDecodeError, IOError):
                    continue

        # 如果传入了 config_path，加载它
        if self._config_path and self._config_path.exists():
            try:
                with open(self._config_path, 'r', encoding='utf-8') as f:
                    self._config_data = json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                raise ConfigError(f"配置文件加载失败: {e}")

    @property
    def data_dir(self) -> Path:
        """获取数据目录"""
        # 优先级：环境变量 > config.json > 默认值
        env_val = os.environ.get('DATA_DIR')
        if env_val:
            path = Path(env_val)
            if not path.is_absolute():
                path = self._project_root / path
            return path

        config_val = self._config_data.get('data_dir')
        if config_val:
            path = Path(config_val)
            if not path.is_absolute():
                path = self._project_root / path
            return path

        # 默认值：项目根目录下的 data 目录
        return self._project_root / "data"

    @property
    def default_periods(self) -> int:
        """获取默认基准月份数量"""
        env_val = os.environ.get('DEFAULT_PERIODS')
        if env_val:
            try:
                return int(env_val)
            except ValueError:
                pass

        return self._config_data.get('default_periods', 6)

    @property
    def flask_host(self) -> str:
        """获取 Flask 监听地址"""
        return os.environ.get('FLASK_HOST', '0.0.0.0')

    @property
    def flask_port(self) -> int:
        """获取 Flask 监听端口"""
        env_val = os.environ.get('FLASK_PORT')
        if env_val:
            try:
                return int(env_val)
            except ValueError:
                pass

        return self._config_data.get('flask_port', 5000)

    @property
    def flask_debug(self) -> bool:
        """获取 Flask 调试模式"""
        env_val = os.environ.get('FLASK_DEBUG')
        if env_val:
            return env_val.lower() in ('true', '1', 'yes', 'on')

        return self._config_data.get('flask_debug', False)

    @property
    def log_level(self) -> str:
        """获取日志级别"""
        env_val = os.environ.get('LOG_LEVEL')
        if env_val:
            return env_val.upper()

        return self._config_data.get('log_level', 'INFO')

    @property
    def log_dir(self) -> Path:
        """获取日志目录"""
        env_val = os.environ.get('LOG_DIR')
        if env_val:
            path = Path(env_val)
            if not path.is_absolute():
                path = self._project_root / path
            return path

        config_val = self._config_data.get('log_dir')
        if config_val:
            path = Path(config_val)
            if not path.is_absolute():
                path = self._project_root / path
            return path

        # 默认值：项目根目录下的 logs 目录
        return self._project_root / "logs"

    @property
    def default_depts(self) -> List[str]:
        """获取默认科室列表"""
        return self._config_data.get('default_depts', [])

    @property
    def output_format(self) -> str:
        """获取默认输出格式"""
        env_val = os.environ.get('OUTPUT_FORMAT')
        if env_val:
            return env_val.lower()

        return self._config_data.get('output_format', 'console')

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置项

        Args:
            key: 配置键名
            default: 默认值

        Returns:
            配置值
        """
        # 尝试作为属性获取
        if hasattr(self, key):
            return getattr(self, key)

        # 尝试从 config.json 获取
        return self._config_data.get(key, default)

    def to_dict(self) -> Dict[str, Any]:
        """
        将配置转换为字典

        Returns:
            配置字典
        """
        return {
            'data_dir': str(self.data_dir),
            'default_periods': self.default_periods,
            'flask_host': self.flask_host,
            'flask_port': self.flask_port,
            'flask_debug': self.flask_debug,
            'log_level': self.log_level,
            'log_dir': str(self.log_dir),
            'default_depts': self.default_depts,
            'output_format': self.output_format,
        }

    def __repr__(self) -> str:
        return f"Config({self.to_dict()})"


def get_config(config_path: Optional[Path] = None) -> Config:
    """
    获取配置单例

    Args:
        config_path: config.json 文件路径（可选）

    Returns:
        Config 实例
    """
    return Config(config_path)
