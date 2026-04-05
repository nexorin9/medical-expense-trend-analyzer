"""
Flask Web API 模块 - 提供归因分析的 RESTful 接口

接口：
- POST /api/analyze - 执行归因分析
- GET /api/depts - 获取科室列表
- GET /api/depts/<code>/trend - 获取科室时间序列趋势
"""

import os
import sys
import json
from pathlib import Path
from typing import Optional, List, Dict, Any

import numpy as np

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from flask import Flask, request, jsonify
from src.data_loader import DataLoader, DataValidationError
from src.data_cleaner import DataCleaner, DataCleanerError
from src.attribution_engine import AttributionEngine, AttributionError
from src.ledger_formatter import LedgerFormatter, LedgerFormatterError
from src.residual_diagnostics import ResidualDiagnostics, ResidualDiagnosticsError
from src.exporter import ExcelExporter, ExcelExporterError
from src.config import get_config


class NumpyEncoder(json.JSONEncoder):
    """自定义 JSON 编码器，处理 numpy 类型"""

    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.bool_):
            return bool(obj)
        return super().default(obj)

# 创建 Flask 应用
app = Flask(__name__)


class APIError(Exception):
    """API 异常"""
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def get_data_dir() -> Path:
    """获取数据目录"""
    try:
        config = get_config()
        return config.data_dir
    except Exception:
        # 配置加载失败时返回默认值
        return project_root / "data"


def load_and_process_data(
    baseline_month: str,
    current_month: str,
    dept_codes: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    加载数据并执行归因分析

    Args:
        baseline_month: 基准月
        current_month: 对比月
        dept_codes: 科室代码列表

    Returns:
        归因分析结果（字典格式）

    Raises:
        APIError: 数据加载或分析失败
    """
    data_dir = get_data_dir()

    # 加载数据
    try:
        loader = DataLoader(data_dir)
        income_df = loader.load_income_data()
        drg_df = loader.load_drg_weights()
        dept_info_df = loader.load_dept_info()
    except (FileNotFoundError, DataValidationError) as e:
        raise APIError(f"数据加载失败: {str(e)}", 500)

    # 清洗和合并数据
    try:
        cleaner = DataCleaner()
        cleaned_income = cleaner.clean_income_data(income_df)
        merged_df = cleaner.merge_data(cleaned_income, drg_df, dept_info_df)
    except DataCleanerError as e:
        raise APIError(f"数据处理失败: {str(e)}", 500)

    # 验证月份
    available_months = cleaner.get_available_months(merged_df)
    if baseline_month not in available_months:
        raise APIError(f"基准月 {baseline_month} 不在数据中，可用月份: {', '.join(available_months)}")
    if current_month not in available_months:
        raise APIError(f"对比月 {current_month} 不在数据中，可用月份: {', '.join(available_months)}")

    # 选取对比期间数据
    try:
        baseline_df, current_df = cleaner.get_period_comparison(
            merged_df, baseline_month, current_month, dept_codes
        )
    except DataCleanerError as e:
        raise APIError(f"期间选取失败: {str(e)}", 400)

    # 执行归因分析
    try:
        engine = AttributionEngine()
        result = engine.analyze(baseline_df, current_df, baseline_month, current_month)
    except AttributionError as e:
        raise APIError(f"归因分析失败: {str(e)}", 500)

    return result


@app.route('/api/analyze', methods=['POST'])
def analyze():
    """
    POST /api/analyze

    执行归因分析

    请求Body (JSON):
    {
        "baseline_month": "202501",   # 基准月（必需）
        "current_month": "202502",     # 对比月（必需）
        "dept_codes": ["D001", "D002"]  # 科室代码列表（可选）
    }

    返回 (JSON):
    {
        "baseline_month": "202501",
        "current_month": "202502",
        "departments": [...],
        "summary": {...}
    }
    """
    try:
        # 解析请求
        data = request.get_json()
        if not data:
            return jsonify({"error": "请求体不能为空"}), 400

        baseline_month = data.get('baseline_month')
        current_month = data.get('current_month')
        dept_codes = data.get('dept_codes')

        # 验证必需参数
        if not baseline_month:
            return jsonify({"error": "baseline_month 为必需参数"}), 400
        if not current_month:
            return jsonify({"error": "current_month 为必需参数"}), 400

        # 验证月份格式
        if not isinstance(baseline_month, str) or len(baseline_month) != 6 or not baseline_month.isdigit():
            return jsonify({"error": "baseline_month 格式错误，应为 YYYYMM"}), 400
        if not isinstance(current_month, str) or len(current_month) != 6 or not current_month.isdigit():
            return jsonify({"error": "current_month 格式错误，应为 YYYYMM"}), 400

        # 验证科室代码格式
        if dept_codes is not None:
            if not isinstance(dept_codes, list):
                return jsonify({"error": "dept_codes 必须是数组"}), 400
            for code in dept_codes:
                if not isinstance(code, str):
                    return jsonify({"error": "科室代码必须是字符串"}), 400

        # 执行分析
        result = load_and_process_data(baseline_month, current_month, dept_codes)

        # 格式化输出
        formatter = LedgerFormatter()
        response_data = formatter.to_dict(result)

        # 使用自定义编码器处理 numpy 类型
        return app.response_class(
            json.dumps(response_data, cls=NumpyEncoder),
            mimetype='application/json'
        )

    except APIError as e:
        return jsonify({"error": e.message}), e.status_code
    except Exception as e:
        return jsonify({"error": f"服务器内部错误: {str(e)}"}), 500


@app.route('/api/depts', methods=['GET'])
def list_depts():
    """
    GET /api/depts

    获取科室列表

    返回 (JSON):
    {
        "depts": [
            {"dept_code": "D001", "dept_name": "心内科", "dept_type": "内科"},
            ...
        ]
    }
    """
    try:
        data_dir = get_data_dir()

        # 加载数据
        try:
            loader = DataLoader(data_dir)
            income_df = loader.load_income_data()
            dept_info_df = loader.load_dept_info()
        except (FileNotFoundError, DataValidationError) as e:
            return jsonify({"error": f"数据加载失败: {str(e)}"}), 500

        # 获取科室列表
        try:
            cleaner = DataCleaner()
            merged_df = cleaner.merge_data(income_df, loader.load_drg_weights(), dept_info_df)
            depts = cleaner.get_dept_list(merged_df)
        except DataCleanerError as e:
            return jsonify({"error": f"数据处理失败: {str(e)}"}), 500

        return jsonify({"depts": depts}), 200

    except Exception as e:
        return jsonify({"error": f"服务器内部错误: {str(e)}"}), 500


@app.route('/api/depts/<code>/trend', methods=['GET'])
def dept_trend(code: str):
    """
    GET /api/depts/<code>/trend

    获取指定科室的时间序列趋势数据

    参数:
        code: 科室代码

    返回 (JSON):
    {
        "dept_code": "D001",
        "dept_name": "心内科",
        "trend": [
            {"month": "202501", "patient_count": 100, "income_amount": 500000},
            {"month": "202502", "patient_count": 110, "income_amount": 550000},
            ...
        ]
    }
    """
    try:
        data_dir = get_data_dir()

        # 加载数据
        try:
            loader = DataLoader(data_dir)
            income_df = loader.load_income_data()
            dept_info_df = loader.load_dept_info()
        except (FileNotFoundError, DataValidationError) as e:
            return jsonify({"error": f"数据加载失败: {str(e)}"}), 500

        # 获取科室信息
        dept_row = dept_info_df[dept_info_df['dept_code'] == code]
        if dept_row.empty:
            return jsonify({"error": f"科室 {code} 不存在"}), 404

        dept_name = dept_row.iloc[0]['dept_name']

        # 筛选该科室数据
        dept_income = income_df[income_df['dept_code'] == code]

        if dept_income.empty:
            return jsonify({"error": f"科室 {code} 无数据"}), 404

        # 按月汇总
        monthly_summary = dept_income.groupby('month').agg({
            'patient_count': 'sum',
            'income_amount': 'sum'
        }).reset_index()

        # 转换为列表格式并按月份排序
        trend = []
        for _, row in monthly_summary.sort_values('month').iterrows():
            trend.append({
                'month': str(int(row['month'])),
                'patient_count': int(row['patient_count']),
                'income_amount': int(row['income_amount'])
            })

        return jsonify({
            'dept_code': code,
            'dept_name': dept_name,
            'trend': trend
        }), 200

    except Exception as e:
        return jsonify({"error": f"服务器内部错误: {str(e)}"}), 500


@app.route('/health', methods=['GET'])
def health():
    """
    GET /health

    健康检查接口

    返回 (JSON):
    {
        "status": "ok",
        "data_version": "202501-202512"
    }
    """
    try:
        data_dir = get_data_dir()
        loader = DataLoader(data_dir)
        income_df = loader.load_income_data()
        drg_df = loader.load_drg_weights()
        dept_info_df = loader.load_dept_info()

        cleaner = DataCleaner()
        months = cleaner.get_available_months(income_df)

        data_version = f"{months[0]}-{months[-1]}" if months else "N/A"

        return jsonify({
            "status": "ok",
            "data_version": data_version
        }), 200

    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


@app.route('/api/metadata', methods=['GET'])
def metadata():
    """
    GET /api/metadata

    获取数据元数据

    返回 (JSON):
    {
        "month_range": ["202501", "202512"],
        "dept_count": 6,
        "drg_count": 20
    }
    """
    try:
        data_dir = get_data_dir()
        loader = DataLoader(data_dir)
        income_df = loader.load_income_data()
        drg_df = loader.load_drg_weights()
        dept_info_df = loader.load_dept_info()

        cleaner = DataCleaner()
        merged_df = cleaner.merge_data(income_df, drg_df, dept_info_df)
        months = cleaner.get_available_months(merged_df)
        depts = cleaner.get_dept_list(merged_df)

        return jsonify({
            "month_range": [months[0], months[-1]] if months else [],
            "dept_count": len(depts),
            "drg_count": len(drg_df)
        }), 200

    except Exception as e:
        return jsonify({"error": f"服务器内部错误: {str(e)}"}), 500


@app.route('/api/export/excel', methods=['POST'])
def export_excel():
    """
    POST /api/export/excel

    导出归因分析结果为 Excel 文件

    请求Body (JSON):
    {
        "baseline_month": "202501",   # 基准月（必需）
        "current_month": "202502",     # 对比月（必需）
        "dept_codes": ["D001", "D002"], # 科室代码列表（可选）
        "include_residuals": true      # 是否包含残差诊断表（可选，默认false）
    }

    返回:
        Excel 文件 (application/vnd.openxmlformats-officedocument.spreadsheetml.sheet)
    """
    import io
    import os
    from flask import make_response

    try:
        # 解析请求
        data = request.get_json()
        if not data:
            return jsonify({"error": "请求体不能为空"}), 400

        baseline_month = data.get('baseline_month')
        current_month = data.get('current_month')
        dept_codes = data.get('dept_codes')
        include_residuals = data.get('include_residuals', False)

        # 验证必需参数
        if not baseline_month:
            return jsonify({"error": "baseline_month 为必需参数"}), 400
        if not current_month:
            return jsonify({"error": "current_month 为必需参数"}), 400

        # 验证月份格式
        if not isinstance(baseline_month, str) or len(baseline_month) != 6 or not baseline_month.isdigit():
            return jsonify({"error": "baseline_month 格式错误，应为 YYYYMM"}), 400
        if not isinstance(current_month, str) or len(current_month) != 6 or not current_month.isdigit():
            return jsonify({"error": "current_month 格式错误，应为 YYYYMM"}), 400

        # 执行分析
        result = load_and_process_data(baseline_month, current_month, dept_codes)

        # 准备残差数据
        residual_result = None
        if include_residuals:
            # 加载数据用于残差计算
            data_dir = get_data_dir()
            loader = DataLoader(data_dir)
            income_df = loader.load_income_data()
            drg_df = loader.load_drg_weights()
            dept_info_df = loader.load_dept_info()

            cleaner = DataCleaner()
            cleaned_income = cleaner.clean_income_data(income_df)
            merged_df = cleaner.merge_data(cleaned_income, drg_df, dept_info_df)
            baseline_df, current_df = cleaner.get_period_comparison(
                merged_df, baseline_month, current_month, dept_codes
            )

            diagnostics = ResidualDiagnostics()
            diagnostics.compute_residuals(baseline_df, current_df, result)
            diagnostics.identify_outliers(threshold_sigma=2.0)

            residual_result = {
                'baseline_month': baseline_month,
                'current_month': current_month,
                'residuals': diagnostics.to_dict()
            }

        # 导出 Excel
        exporter = ExcelExporter()
        output = io.BytesIO()
        exporter.export_to_excel(
            result,
            output,
            include_residuals=include_residuals,
            residual_result=residual_result
        )
        output.seek(0)

        # 生成文件名
        filename = f"attribution_{baseline_month}_{current_month}.xlsx"

        # 返回文件
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        response.headers['Content-Disposition'] = f'attachment; filename*=UTF-8\'\'{filename}'

        return response

    except APIError as e:
        return jsonify({"error": e.message}), e.status_code
    except ExcelExporterError as e:
        return jsonify({"error": f"Excel 导出失败: {str(e)}"}), 500
    except Exception as e:
        return jsonify({"error": f"服务器内部错误: {str(e)}"}), 500


@app.errorhandler(404)
def not_found(error):
    """404 错误处理"""
    return jsonify({"error": "接口不存在"}), 404


@app.errorhandler(500)
def internal_error(error):
    """500 错误处理"""
    return jsonify({"error": "服务器内部错误"}), 500


if __name__ == '__main__':
    # 从配置获取 Flask 设置
    try:
        config = get_config()
        host = config.flask_host
        port = config.flask_port
        debug = config.flask_debug
    except Exception:
        # 配置加载失败时使用环境变量或默认值
        host = os.environ.get('FLASK_HOST', '0.0.0.0')
        port = int(os.environ.get('FLASK_PORT', 5000))
        debug = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'

    print(f"启动 Flask Web API 服务...")
    print(f"数据目录: {get_data_dir()}")
    print(f"访问地址: http://{host}:{port}")
    print(f"API 端点:")
    print(f"  - POST /api/analyze - 执行归因分析")
    print(f"  - GET  /api/depts - 获取科室列表")
    print(f"  - GET  /api/depts/<code>/trend - 获取科室趋势")
    print(f"  - GET  /health - 健康检查")
    print(f"  - GET  /api/metadata - 数据元数据")
    print(f"  - POST /api/export/excel - 导出 Excel 文件")

    app.run(host=host, port=port, debug=debug)