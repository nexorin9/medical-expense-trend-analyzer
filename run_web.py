#!/usr/bin/env python3
"""
Flask Web 服务启动脚本

用法：
    python run_web.py

环境变量：
    FLASK_HOST     - 服务器地址（默认 0.0.0.0）
    FLASK_PORT     - 服务器端口（默认 5000）
    FLASK_DEBUG    - 调试模式（默认 False）
    DATA_DIR       - 数据目录路径（默认 ./data）

示例：
    FLASK_PORT=8080 python run_web.py
    FLASK_DEBUG=true python run_web.py
"""

import os
import sys
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = os.environ.get('DATA_DIR', str(PROJECT_ROOT / "data"))

# 添加项目根目录到 Python 路径
sys.path.insert(0, str(PROJECT_ROOT))

# 导入 Flask 应用
from src.web_api import app, get_data_dir


def main():
    """启动 Flask Web 服务"""
    # 从环境变量获取配置
    host = os.environ.get('FLASK_HOST', '0.0.0.0')
    port = int(os.environ.get('FLASK_PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'

    print("=" * 60)
    print("科室医疗收入归因分析器 - Web 服务")
    print("=" * 60)
    print(f"数据目录: {get_data_dir()}")
    print(f"访问地址: http://{host}:{port}")
    print(f"调试模式: {'开启' if debug else '关闭'}")
    print("-" * 60)
    print("API 端点:")
    print("  - POST /api/analyze           执行归因分析")
    print("  - GET  /api/depts             获取科室列表")
    print("  - GET  /api/depts/<code>/trend  获取科室趋势")
    print("  - GET  /health                健康检查")
    print("  - GET  /api/metadata          数据元数据")
    print("-" * 60)
    print("按 Ctrl+C 停止服务")
    print("=" * 60)

    try:
        app.run(host=host, port=port, debug=debug)
    except KeyboardInterrupt:
        print("\n服务已停止")
        sys.exit(0)


if __name__ == '__main__':
    main()
