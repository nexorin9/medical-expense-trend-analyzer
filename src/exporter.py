"""
Excel 导出模块 - 将归因分析结果导出为格式化的 Excel 文件

提供多工作表 Excel 导出功能：汇总表、科室明细表、残差诊断表。
"""

import pandas as pd
from typing import Dict, List, Any, Optional
from pathlib import Path

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from openpyxl.utils.dataframe import dataframe_to_rows
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


class ExcelExporterError(Exception):
    """Excel 导出异常"""
    pass


class ExcelExporter:
    """
    Excel 导出器类

    将归因分析结果导出为格式化的 Excel 文件，包含：
    1. 汇总表 - 全部科室合计的归因汇总
    2. 科室明细表 - 各科室的详细归因数据
    3. 残差诊断表 - 残差诊断结果（可选）
    """

    # 样式定义
    HEADER_FONT = Font(name='微软雅黑', bold=True, size=11, color='FFFFFF')
    HEADER_FILL = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
    HEADER_ALIGNMENT = Alignment(horizontal='center', vertical='center', wrap_text=True)

    SUBHEADER_FONT = Font(name='微软雅黑', bold=True, size=10)
    SUBHEADER_FILL = PatternFill(start_color='D9E2F3', end_color='D9E2F3', fill_type='solid')

    DATA_FONT = Font(name='微软雅黑', size=10)
    DATA_ALIGNMENT = Alignment(horizontal='right', vertical='center')

    TITLE_FONT = Font(name='微软雅黑', bold=True, size=14)
    TITLE_ALIGNMENT = Alignment(horizontal='center', vertical='center')

    THIN_BORDER = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )

    def __init__(self):
        """初始化 Excel 导出器"""
        if not HAS_OPENPYXL:
            raise ExcelExporterError(
                "openpyxl 库未安装，请运行: pip install openpyxl"
            )

    def _apply_header_style(self, worksheet, row: int, num_cols: int) -> None:
        """应用表头样式"""
        for col in range(1, num_cols + 1):
            cell = worksheet.cell(row=row, column=col)
            cell.font = self.HEADER_FONT
            cell.fill = self.HEADER_FILL
            cell.alignment = self.HEADER_ALIGNMENT
            cell.border = self.THIN_BORDER

    def _apply_subheader_style(self, worksheet, row: int, num_cols: int) -> None:
        """应用子表头样式"""
        for col in range(1, num_cols + 1):
            cell = worksheet.cell(row=row, column=col)
            cell.font = self.SUBHEADER_FONT
            cell.fill = self.SUBHEADER_FILL
            cell.alignment = self.DATA_ALIGNMENT
            cell.border = self.THIN_BORDER

    def _apply_data_style(self, worksheet, row: int, num_cols: int) -> None:
        """应用数据样式"""
        for col in range(1, num_cols + 1):
            cell = worksheet.cell(row=row, column=col)
            cell.font = self.DATA_FONT
            cell.alignment = self.DATA_ALIGNMENT
            cell.border = self.THIN_BORDER

    def _auto_width(self, worksheet) -> None:
        """自动调整列宽"""
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                except:
                    pass
            adjusted_width = min(max_length + 2, 40)
            worksheet.column_dimensions[column_letter].width = adjusted_width

    def _format_number(self, value: float, decimal_places: int = 2) -> str:
        """格式化数字为千分位字符串"""
        if value is None:
            return ''
        return f"{value:,.{decimal_places}f}"

    def _add_title(self, worksheet, title: str, num_cols: int) -> None:
        """添加标题行"""
        worksheet.cell(row=1, column=1, value=title)
        cell = worksheet.cell(row=1, column=1)
        cell.font = self.TITLE_FONT
        cell.alignment = self.TITLE_ALIGNMENT
        worksheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=num_cols)
        worksheet.row_dimensions[1].height = 30

    def _create_summary_sheet(self, workbook: Workbook, analysis_result: Dict[str, Any]) -> None:
        """创建汇总表"""
        ws = workbook.create_sheet(title="汇总表")

        baseline_month = analysis_result.get('baseline_month', '')
        current_month = analysis_result.get('current_month', '')

        # 标题
        self._add_title(ws, f"科室医疗收入归因分析汇总报告 ({baseline_month} → {current_month})", 8)

        # 计算汇总数据
        total_baseline = 0.0
        total_current = 0.0
        total_change = 0.0
        total_weight = 0.0
        total_volume = 0.0
        total_mix = 0.0
        total_residual = 0.0

        for dept_data in analysis_result.get('departments', {}).values():
            total_baseline += dept_data.get('baseline_income', 0)
            total_current += dept_data.get('current_income', 0)
            total_change += dept_data.get('absolute_change', 0)
            factors = dept_data.get('factors', {})
            total_weight += factors.get('weight_factor', 0)
            total_volume += factors.get('volume_factor', 0)
            total_mix += factors.get('mix_factor', 0)
            total_residual += factors.get('residual', 0)

        relative_change = (total_change / total_baseline) if total_baseline != 0 else 0
        total_factor_sum = total_weight + total_volume + total_mix + total_residual

        # 表头
        headers = ['指标', '基准期', '对比期', '变化量', '变化率', '说明']
        row_num = 3
        for col, header in enumerate(headers, 1):
            ws.cell(row=row_num, column=col, value=header)
        self._apply_header_style(ws, row_num, len(headers))

        # 数据行
        data_rows = [
            ('基准期收入', self._format_number(total_baseline), '', '', '', '单位：元'),
            ('对比期收入', '', self._format_number(total_current), '', '', '单位：元'),
            ('收入变化', '', '', self._format_number(total_change), f"{relative_change*100:+.2f}%", ''),
            ('DRG权重因子贡献', '', '', self._format_number(total_weight),
             f"{total_weight/total_change*100:+.2f}%" if total_change != 0 else 'N/A', '权重变化的影响'),
            ('服务量因子贡献', '', '', self._format_number(total_volume),
             f"{total_volume/total_change*100:+.2f}%" if total_change != 0 else 'N/A', '人次变化的影响'),
            ('病种结构因子贡献', '', '', self._format_number(total_mix),
             f"{total_mix/total_change*100:+.2f}%" if total_change != 0 else 'N/A', '病种结构变化的影响'),
            ('残差/交互项', '', '', self._format_number(total_residual),
             f"{total_residual/total_change*100:+.2f}%" if total_change != 0 else 'N/A', '交叉影响'),
            ('因子合计', '', '', self._format_number(total_factor_sum), '', '验证：应接近收入变化'),
            ('验证差值', '', '', self._format_number(total_change - total_factor_sum), '', '接近0表示归因准确'),
        ]

        for i, row_data in enumerate(data_rows, 1):
            row_num = 3 + i
            for col, value in enumerate(row_data, 1):
                ws.cell(row=row_num, column=col, value=value)
            self._apply_data_style(ws, row_num, len(headers))

        # 设置列宽
        ws.column_dimensions['A'].width = 20
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 20

    def _create_detail_sheet(self, workbook: Workbook, analysis_result: Dict[str, Any]) -> None:
        """创建科室明细表"""
        ws = workbook.create_sheet(title="科室明细表")

        baseline_month = analysis_result.get('baseline_month', '')
        current_month = analysis_result.get('current_month', '')

        # 标题
        self._add_title(ws, f"科室归因明细 ({baseline_month} → {current_month})", 11)

        # 表头
        headers = [
            '科室编码', '科室名称', '基准期收入', '对比期收入',
            '收入变化', '变化率',
            'DRG权重因子', '服务量因子', '病种结构因子', '残差', '验证状态'
        ]
        row_num = 3
        for col, header in enumerate(headers, 1):
            ws.cell(row=row_num, column=col, value=header)
        self._apply_header_style(ws, row_num, len(headers))

        # 数据行
        row_num = 4
        for dept_code, dept_data in analysis_result.get('departments', {}).items():
            dept_name = dept_data.get('dept_name', dept_code)
            baseline_income = dept_data.get('baseline_income', 0)
            current_income = dept_data.get('current_income', 0)
            absolute_change = dept_data.get('absolute_change', 0)
            relative_change = dept_data.get('relative_change', 0)
            factors = dept_data.get('factors', {})
            verification = dept_data.get('verification', False)

            values = [
                dept_code,
                dept_name,
                baseline_income,
                current_income,
                absolute_change,
                relative_change,
                factors.get('weight_factor', 0),
                factors.get('volume_factor', 0),
                factors.get('mix_factor', 0),
                factors.get('residual', 0),
                '通过' if verification else '未通过'
            ]

            for col, value in enumerate(values, 1):
                cell = ws.cell(row=row_num, column=col, value=value)
                # 数字格式化
                if col in [3, 4, 5, 7, 8, 9, 10] and isinstance(value, (int, float)):
                    cell.number_format = '#,##0.00'
                elif col == 6 and isinstance(value, (int, float)):
                    cell.number_format = '0.00%'

            self._apply_data_style(ws, row_num, len(headers))
            row_num += 1

        # 添加因子明细小计行
        row_num += 1
        ws.cell(row=row_num, column=1, value='合计')
        ws.cell(row=row_num, column=1).font = self.SUBHEADER_FONT

        total_baseline = sum(d.get('baseline_income', 0) for d in analysis_result.get('departments', {}).values())
        total_current = sum(d.get('current_income', 0) for d in analysis_result.get('departments', {}).values())
        total_change = sum(d.get('absolute_change', 0) for d in analysis_result.get('departments', {}).values())
        total_weight = sum(d.get('factors', {}).get('weight_factor', 0) for d in analysis_result.get('departments', {}).values())
        total_volume = sum(d.get('factors', {}).get('volume_factor', 0) for d in analysis_result.get('departments', {}).values())
        total_mix = sum(d.get('factors', {}).get('mix_factor', 0) for d in analysis_result.get('departments', {}).values())
        total_residual = sum(d.get('factors', {}).get('residual', 0) for d in analysis_result.get('departments', {}).values())

        totals = ['', '', total_baseline, total_current, total_change, '', total_weight, total_volume, total_mix, total_residual, '']
        for col, value in enumerate(totals, 1):
            cell = ws.cell(row=row_num, column=col, value=value)
            if col in [3, 4, 5, 7, 8, 9, 10] and isinstance(value, (int, float)):
                cell.number_format = '#,##0.00'
            cell.font = self.SUBHEADER_FONT
        self._apply_subheader_style(ws, row_num, len(headers))

        # 调整列宽
        ws.column_dimensions['A'].width = 12
        ws.column_dimensions['B'].width = 15
        ws.column_dimensions['C'].width = 15
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 15
        ws.column_dimensions['F'].width = 10
        ws.column_dimensions['G'].width = 15
        ws.column_dimensions['H'].width = 15
        ws.column_dimensions['I'].width = 15
        ws.column_dimensions['J'].width = 15
        ws.column_dimensions['K'].width = 10

    def _create_residual_sheet(self, workbook: Workbook, residual_result: Dict[str, Any]) -> None:
        """创建残差诊断表"""
        ws = workbook.create_sheet(title="残差诊断表")

        baseline_month = residual_result.get('baseline_month', '')
        current_month = residual_result.get('current_month', '')

        # 标题
        self._add_title(ws, f"残差诊断分析 ({baseline_month} → {current_month})", 15)

        residuals = residual_result.get('residuals', [])

        if not residuals:
            ws.cell(row=3, column=1, value="无残差数据")
            return

        # 表头
        headers = [
            '科室编码', '科室名称',
            '基准期收入', '对比期收入', '实际变化', '预测变化',
            '残差', '残差占比(%)',
            '基准期人次', '对比期人次', '人次变化',
            '基准期均权', '对比期均权', '权重变化',
            'Z分数', '是否异常'
        ]
        row_num = 3
        for col, header in enumerate(headers, 1):
            ws.cell(row=row_num, column=col, value=header)
        self._apply_header_style(ws, row_num, len(headers))

        # 数据行
        row_num = 4
        for residual in residuals:
            values = [
                residual.get('dept_code', ''),
                residual.get('dept_name', ''),
                residual.get('baseline_income', 0),
                residual.get('current_income', 0),
                residual.get('actual_change', 0),
                residual.get('predicted_change', 0),
                residual.get('residual', 0),
                residual.get('residual_pct', 0),
                residual.get('baseline_patients', 0),
                residual.get('current_patients', 0),
                residual.get('patient_change', 0),
                residual.get('baseline_avg_weight', 0),
                residual.get('current_avg_weight', 0),
                residual.get('weight_change', 0),
                residual.get('z_score', 0),
                '是' if residual.get('is_outlier', False) else '否'
            ]

            for col, value in enumerate(values, 1):
                cell = ws.cell(row=row_num, column=col, value=value)
                # 数字格式化
                if col in [3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14] and isinstance(value, (int, float)):
                    cell.number_format = '#,##0.00'
                elif col == 8 and isinstance(value, (int, float)):
                    cell.number_format = '0.00%'
                elif col == 15 and isinstance(value, (int, float)):
                    cell.number_format = '0.00'

            self._apply_data_style(ws, row_num, len(headers))
            row_num += 1

        # 统计信息
        row_num += 1
        ws.cell(row=row_num, column=1, value='统计汇总')
        ws.cell(row=row_num, column=1).font = self.SUBHEADER_FONT

        if residuals:
            residuals_values = [r.get('residual', 0) for r in residuals]
            mean_residual = sum(residuals_values) / len(residuals_values) if residuals_values else 0
            outliers = [r for r in residuals if r.get('is_outlier', False)]

            stats = [
                '', '', '', '', '', '',
                f"均值: {mean_residual:,.2f}",
                f"异常数: {len(outliers)}/{len(residuals)}",
                '', '', '', '', '', '', ''
            ]
            for col, value in enumerate(stats, 1):
                cell = ws.cell(row=row_num, column=col, value=value)
                if isinstance(value, str) and value:
                    cell.font = self.SUBHEADER_FONT
            self._apply_subheader_style(ws, row_num, len(headers))

        # 调整列宽
        for col in range(1, 16):
            ws.column_dimensions[chr(64 + col) if col < 26 else 'A' + chr(64 + col - 26)].width = 12

    def export_to_excel(
        self,
        analysis_result: Dict[str, Any],
        filepath: str,
        include_residuals: bool = False,
        residual_result: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        将归因结果导出为格式化的 Excel 文件

        Args:
            analysis_result: 归因分析结果
            filepath: 导出文件路径
            include_residuals: 是否包含残差诊断表
            residual_result: 残差诊断结果（可选）

        Raises:
            ExcelExporterError: 导出失败
        """
        if not analysis_result or 'departments' not in analysis_result:
            raise ExcelExporterError("无效的归因分析结果")

        try:
            workbook = Workbook()

            # 移除默认的 Sheet
            default_sheet = workbook.active
            workbook.remove(default_sheet)

            # 创建各工作表
            self._create_summary_sheet(workbook, analysis_result)
            self._create_detail_sheet(workbook, analysis_result)

            if include_residuals and residual_result:
                self._create_residual_sheet(workbook, residual_result)

            # 保存文件
            workbook.save(filepath)

        except PermissionError:
            raise ExcelExporterError(f"文件写入权限被拒绝: {filepath}")
        except Exception as e:
            raise ExcelExporterError(f"Excel 导出失败: {str(e)}")

    def export_multi_period(
        self,
        analysis_results: List[Dict[str, Any]],
        filepath: str
    ) -> None:
        """
        导出多期间对比 Excel 文件

        Args:
            analysis_results: 多个归因分析结果列表
            filepath: 导出文件路径

        Raises:
            ExcelExporterError: 导出失败
        """
        if not analysis_results:
            raise ExcelExporterError("归因分析结果列表为空")

        try:
            workbook = Workbook()
            default_sheet = workbook.active
            workbook.remove(default_sheet)

            # 创建多期间对比表
            ws = workbook.create_sheet(title="多期间对比")

            # 标题
            self._add_title(ws, "科室医疗收入归因分析 - 多期间对比", 11)

            # 表头
            headers = [
                '期间', '科室编码', '科室名称',
                '基准期收入', '对比期收入', '收入变化', '变化率',
                'DRG权重因子', '服务量因子', '病种结构因子', '残差'
            ]
            row_num = 3
            for col, header in enumerate(headers, 1):
                ws.cell(row=row_num, column=col, value=header)
            self._apply_header_style(ws, row_num, len(headers))

            # 数据行
            row_num = 4
            for result in analysis_results:
                baseline_month = result.get('baseline_month', '')
                current_month = result.get('current_month', '')
                period_label = f"{baseline_month}→{current_month}"

                for dept_code, dept_data in result.get('departments', {}).items():
                    dept_name = dept_data.get('dept_name', dept_code)
                    baseline_income = dept_data.get('baseline_income', 0)
                    current_income = dept_data.get('current_income', 0)
                    absolute_change = dept_data.get('absolute_change', 0)
                    relative_change = dept_data.get('relative_change', 0)
                    factors = dept_data.get('factors', {})

                    values = [
                        period_label,
                        dept_code,
                        dept_name,
                        baseline_income,
                        current_income,
                        absolute_change,
                        relative_change,
                        factors.get('weight_factor', 0),
                        factors.get('volume_factor', 0),
                        factors.get('mix_factor', 0),
                        factors.get('residual', 0)
                    ]

                    for col, value in enumerate(values, 1):
                        cell = ws.cell(row=row_num, column=col, value=value)
                        if col in [4, 5, 6, 8, 9, 10, 11] and isinstance(value, (int, float)):
                            cell.number_format = '#,##0.00'
                        elif col == 7 and isinstance(value, (int, float)):
                            cell.number_format = '0.00%'

                    self._apply_data_style(ws, row_num, len(headers))
                    row_num += 1

            # 调整列宽
            ws.column_dimensions['A'].width = 15
            ws.column_dimensions['B'].width = 12
            ws.column_dimensions['C'].width = 15
            for col in ['D', 'E', 'F', 'G', 'H', 'I', 'J', 'K']:
                ws.column_dimensions[col].width = 14

            # 保存
            workbook.save(filepath)

        except Exception as e:
            raise ExcelExporterError(f"多期间 Excel 导出失败: {str(e)}")