"""
测试配置管理模块
"""

import os
import json
import tempfile
from pathlib import Path
import pytest

# 添加项目根目录到 Python 路径
import sys
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def reset_config_singleton():
    """重置 Config 单例"""
    from src.config import Config
    Config._instance = None
    Config._initialized = False


def clear_env_vars():
    """清除配置相关的环境变量"""
    for key in ['DATA_DIR', 'DEFAULT_PERIODS', 'FLASK_HOST', 'FLASK_PORT', 'FLASK_DEBUG', 'LOG_LEVEL', 'LOG_DIR', 'OUTPUT_FORMAT']:
        os.environ.pop(key, None)


@pytest.fixture(autouse=True)
def clean_config_state():
    """每个测试前后清理配置状态"""
    reset_config_singleton()
    clear_env_vars()
    yield
    reset_config_singleton()
    clear_env_vars()


class TestConfig:
    """测试 Config 配置管理类"""

    def test_config_singleton(self):
        """测试单例模式"""
        from src.config import Config, get_config

        config1 = Config()
        config2 = Config()

        assert config1 is config2
        assert config1 is get_config()

    def test_config_default_data_dir(self):
        """测试默认数据目录"""
        from src.config import Config

        config = Config()
        expected = project_root / "data"

        assert config.data_dir == expected

    def test_config_default_periods(self):
        """测试默认基准月份数量"""
        from src.config import Config

        config = Config()

        assert config.default_periods == 6

    def test_config_flask_settings(self):
        """测试 Flask 配置"""
        from src.config import Config

        config = Config()

        assert config.flask_host == '0.0.0.0'
        assert config.flask_port == 5000
        assert config.flask_debug == False

    def test_config_log_settings(self):
        """测试日志配置"""
        from src.config import Config

        config = Config()

        assert config.log_level == 'INFO'
        assert config.log_dir == project_root / "logs"

    def test_config_env_override(self):
        """测试环境变量覆盖"""
        from src.config import Config

        # 设置环境变量
        os.environ['DATA_DIR'] = '/custom/data'
        os.environ['DEFAULT_PERIODS'] = '12'
        os.environ['FLASK_PORT'] = '8080'

        config = Config()

        # 在 Windows 上，Path('/custom/data') 会被解析为驱动器路径
        # 所以我们检查路径是否为绝对路径且指向正确位置
        data_dir = config.data_dir
        assert data_dir.is_absolute()
        assert 'custom' in str(data_dir)
        assert config.default_periods == 12
        assert config.flask_port == 8080

    def test_config_json_loading(self):
        """测试从 config.json 加载配置"""
        from src.config import Config

        # 创建临时 config.json
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump({
                'data_dir': 'custom_data',
                'default_periods': 10,
                'flask_port': 9000
            }, f)
            temp_config_path = f.name

        try:
            config = Config(config_path=Path(temp_config_path))

            assert config.default_periods == 10
            assert config.flask_port == 9000
        finally:
            os.unlink(temp_config_path)

    def test_config_to_dict(self):
        """测试配置转字典"""
        from src.config import Config

        config = Config()
        config_dict = config.to_dict()

        assert isinstance(config_dict, dict)
        assert 'data_dir' in config_dict
        assert 'default_periods' in config_dict
        assert 'flask_host' in config_dict
        assert 'flask_port' in config_dict
        assert 'flask_debug' in config_dict

    def test_config_get_method(self):
        """测试 get 方法"""
        from src.config import Config

        config = Config()

        # 通过属性名获取
        assert config.get('default_periods') == 6

        # 获取不存在的键，返回默认值
        assert config.get('nonexistent_key', 'default_value') == 'default_value'

    def test_config_repr(self):
        """测试 __repr__ 方法"""
        from src.config import Config

        config = Config()
        repr_str = repr(config)

        assert 'Config' in repr_str

    def test_relative_path_resolution(self):
        """测试相对路径解析"""
        from src.config import Config

        # 创建临时 config.json 使用相对路径
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump({
                'data_dir': 'my_data',
                'log_dir': 'my_logs'
            }, f)
            temp_config_path = f.name

        try:
            config = Config(config_path=Path(temp_config_path))

            # 相对路径应该被解析为相对于项目根目录
            assert config.data_dir == project_root / 'my_data'
            assert config.log_dir == project_root / 'my_logs'
        finally:
            os.unlink(temp_config_path)

    def test_config_error_class(self):
        """测试 ConfigError 异常类"""
        from src.config import ConfigError

        error = ConfigError("Test error message")
        assert str(error) == "Test error message"


class TestConfigIntegration:
    """测试配置与 CLI/Web API 集成"""

    def test_config_import_from_package(self):
        """测试从包导入 Config"""
        from src import Config, ConfigError, get_config

        assert Config is not None
        assert ConfigError is not None
        assert get_config is not None

    def test_cli_uses_config(self):
        """测试 CLI 使用配置"""
        from src.cli import get_data_dir_from_config

        data_dir = get_data_dir_from_config()
        assert data_dir == project_root / "data"

    def test_web_api_uses_config(self):
        """测试 Web API 使用配置"""
        from src.web_api import get_data_dir

        data_dir = get_data_dir()
        assert data_dir == project_root / "data"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
