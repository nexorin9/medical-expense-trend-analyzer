"""
CLI 入口模块 - 科室医疗收入归因分析命令行工具

使用 Click 框架实现，提供 analyze 命令进行归因分析。
"""

import os
import sys
import click
import pandas as pd
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.data_loader import DataLoader, DataValidationError
from src.data_cleaner import DataCleaner, DataCleanerError
from src.attribution_engine import AttributionEngine, AttributionError
from src.ledger_formatter import LedgerFormatter, LedgerFormatterError
from src.residual_diagnostics import ResidualDiagnostics, ResidualDiagnosticsError
from src.exporter import ExcelExporter, ExcelExporterError
from src.config import Config, ConfigError, get_config


def get_data_dir_from_config():
    """从配置获取数据目录"""
    try:
        config = get_config()
        return config.data_dir
    except Exception:
        # 配置加载失败时返回默认值
        return project_root / "data"


class CLIError(Exception):
    """CLI 异常"""
    pass


def validate_month(ctx, param, value):
    """验证月份格式"""
    if value is not None:
        if not isinstance(value, str) or len(value) != 6 or not value.isdigit():
            raise click.BadParameter("月份格式应为 YYYYMM，如 202501")
    return value


def find_data_dir(ctx, param, value):
    """查找数据目录"""
    if value is not None:
        data_dir = Path(value)
        if not data_dir.exists():
            raise click.BadParameter(f"数据目录不存在: {value}")
        return data_dir
    # 从配置获取数据目录
    default_dir = get_data_dir_from_config()
    if default_dir.exists():
        return default_dir
    # 尝试相对于 CLI 脚本的位置
    cli_data_dir = Path(__file__).parent.parent / "data"
    if cli_data_dir.exists():
        return cli_data_dir
    raise click.BadParameter(f"未找到数据目录，请使用 --data-dir 指定")


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """
    科室医疗收入归因分析器

    将科室月度收入变化分解为 DRG 权重因子、服务量因子、病种结构因子，
    输出归因台账（Ledger），供院长办和财务精准管理决策。
    """
    pass


@cli.command()
@click.option(
    "--baseline",
    "--baseline-month",
    "-b",
    required=True,
    callback=validate_month,
    help="基准月份（格式：YYYYMM，如 202501）"
)
@click.option(
    "--current",
    "--current-month",
    "-c",
    required=True,
    callback=validate_month,
    help="对比月份（格式：YYYYMM，如 202502）"
)
@click.option(
    "--dept",
    "--dept-code",
    "-d",
    multiple=True,
    help="科室代码（可指定多个，默认分析所有科室）"
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="输出 CSV 文件路径（默认输出到控制台）"
)
@click.option(
    "--format",
    "-f",
    type=click.Choice(["csv", "console", "summary"], case_sensitive=False),
    default="console",
    help="输出格式：csv（CSV文件）、console（控制台表格）、summary（汇总报告）"
)
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    callback=find_data_dir,
    help="数据目录路径"
)
@click.option(
    "--include-details/--no-details",
    default=True,
    help="是否包含因子明细（默认包含）"
)
@click.option(
    "--ledger-type",
    type=click.Choice(["detail", "summary"], case_sensitive=False),
    default="detail",
    help="台账类型：detail（明细）、summary（汇总）"
)
@click.option(
    "--residuals/--no-residuals",
    default=False,
    help="是否输出残差诊断报告（默认关闭）"
)
@click.option(
    "--residuals-output",
    type=click.Path(),
    help="残差分布图输出路径（如 residual_plot.png）"
)
@click.option(
    "--excel",
    "-e",
    type=click.Path(),
    help="Excel 导出路径（如 attribution.xlsx）"
)
def analyze(
    baseline,
    current,
    dept,
    output,
    format,
    data_dir,
    include_details,
    ledger_type,
    residuals,
    residuals_output,
    excel
):
    """
    执行归因分析

    分析基准月到对比月期间，各科室医疗收入变化的归因情况。
    收入变化分解为：DRG权重因子、服务量因子、病种结构因子、残差。
    """
    try:
        # 解析科室代码列表
        dept_codes = list(dept) if dept else None

        click.echo(f"=" * 60)
        click.echo(f"科室医疗收入归因分析")
        click.echo(f"=" * 60)
        click.echo(f"基准月: {baseline}")
        click.echo(f"对比月: {current}")
        if dept_codes:
            click.echo(f"指定科室: {', '.join(dept_codes)}")
        else:
            click.echo(f"指定科室: 全部")
        click.echo(f"-" * 60)

        # 第一步：加载数据
        click.echo("正在加载数据...")

        if data_dir is None:
            data_dir = get_data_dir_from_config()

        loader = DataLoader(data_dir)

        try:
            income_df = loader.load_income_data()
            drg_df = loader.load_drg_weights()
            dept_info_df = loader.load_dept_info()
        except DataValidationError as e:
            click.echo(f"[ERROR] 数据加载失败: {str(e)}", err=True)
            sys.exit(1)

        click.echo(f"  - 收入数据: {len(income_df)} 条记录")
        click.echo(f"  - DRG权重: {len(drg_df)} 条记录")
        click.echo(f"  - 科室信息: {len(dept_info_df)} 条记录")

        # 第二步：清洗和合并数据
        click.echo("正在清洗和合并数据...")

        cleaner = DataCleaner()

        try:
            cleaned_income = cleaner.clean_income_data(income_df)
            merged_df = cleaner.merge_data(cleaned_income, drg_df, dept_info_df)
        except DataCleanerError as e:
            click.echo(f"[ERROR] 数据处理失败: {str(e)}", err=True)
            sys.exit(1)

        # 获取可用月份
        available_months = cleaner.get_available_months(merged_df)
        click.echo(f"  - 可用月份: {', '.join(available_months)}")

        # 检查指定月份是否存在
        if baseline not in available_months:
            click.echo(f"[ERROR] 基准月 {baseline} 不在数据中，可用月份: {', '.join(available_months)}", err=True)
            sys.exit(1)
        if current not in available_months:
            click.echo(f"[ERROR] 对比月 {current} 不在数据中，可用月份: {', '.join(available_months)}", err=True)
            sys.exit(1)

        # 第三步：选取对比期间数据
        click.echo("正在选取对比期间数据...")

        try:
            baseline_df, current_df = cleaner.get_period_comparison(
                merged_df, baseline, current, dept_codes
            )
        except DataCleanerError as e:
            click.echo(f"[ERROR] 期间选取失败: {str(e)}", err=True)
            sys.exit(1)

        click.echo(f"  - 基准月 {baseline}: {len(baseline_df)} 条记录")
        click.echo(f"  - 对比月 {current}: {len(current_df)} 条记录")

        # 第四步：执行归因分析
        click.echo("正在执行归因分析...")

        engine = AttributionEngine()

        try:
            result = engine.analyze(baseline_df, current_df, baseline, current)
        except AttributionError as e:
            click.echo(f"[ERROR] 归因分析失败: {str(e)}", err=True)
            sys.exit(1)

        # 第五步：格式化输出
        click.echo("正在格式化输出...")

        formatter = LedgerFormatter()

        if format.lower() == "csv" or output:
            # 输出 CSV
            output_path = output or f"attribution_{baseline}_{current}.csv"
            ledger_type_to_use = ledger_type.lower()

            if ledger_type_to_use == "detail":
                df = formatter.format_attribution_ledger(result, include_details=include_details)
            else:
                df = formatter.format_summary_ledger(result)

            df.to_csv(output_path, index=False, encoding='utf-8-sig')
            click.echo(f"[OK] CSV 已导出: {output_path}")

        elif format.lower() == "summary":
            # 输出汇总报告
            summary_df = formatter.format_summary_ledger(result)

            click.echo("")
            click.echo(f"{'=' * 60}")
            click.echo(f"归因分析汇总报告")
            click.echo(f"{'=' * 60}")

            # 提取汇总行
            total_row = summary_df[summary_df['科室编码'] == 'TOTAL'].iloc[0]

            click.echo(f"\n基准月: {baseline}  →  对比月: {current}")
            click.echo(f"\n收入变化:")
            click.echo(f"  基准期收入: {total_row['基准期收入']:,.2f} 元")
            click.echo(f"  对比期收入: {total_row['对比期收入']:,.2f} 元")
            click.echo(f"  收入变化: {total_row['收入变化']:+,.2f} 元")
            click.echo(f"  变化率: {total_row['变化率']*100:+.2f}%")

            click.echo(f"\n因子贡献:")
            click.echo(f"  DRG权重因子: {total_row['DRG权重因子贡献']:+,.2f} 元")
            click.echo(f"  服务量因子: {total_row['服务量因子贡献']:+,.2f} 元")
            click.echo(f"  病种结构因子: {total_row['病种结构因子贡献']:+,.2f} 元")
            click.echo(f"  残差/交互项: {total_row['残差贡献']:+,.2f} 元")
            click.echo(f"  因子合计: {total_row['因子合计']:+,.2f} 元")

            verification_diff = total_row['验证差值']
            click.echo(f"\n验证: 因子合计与收入变化差值 = {verification_diff:.2f} 元")
            if abs(verification_diff) < 1.0:
                click.echo(f"  ✓ 验证通过（差值 < 1 元）")
            else:
                click.echo(f"  ⚠ 验证未通过（差值较大）")

        else:
            # 输出控制台表格
            if ledger_type.lower() == "detail":
                df = formatter.format_attribution_ledger(result, include_details=include_details)
            else:
                df = formatter.format_summary_ledger(result)

            click.echo("")
            click.echo(f"{'=' * 80}")
            click.echo(f"归因分析台账")
            click.echo(f"{'=' * 80}")

            # 使用 tabulate 风格输出（简化版）
            if ledger_type.lower() == "detail":
                # 按科室分组输出
                depts = df['科室编码'].unique()
                for dept_code in depts:
                    if dept_code == 'TOTAL':
                        continue
                    dept_df = df[df['科室编码'] == dept_code]
                    if len(dept_df) == 0:
                        continue

                    first_row = dept_df.iloc[0]
                    click.echo(f"\n科室: {first_row['科室名称']} ({dept_code})")
                    click.echo(f"  基准期收入: {first_row['基准期收入']:,.2f} 元")
                    click.echo(f"  对比期收入: {first_row['对比期收入']:,.2f} 元")
                    click.echo(f"  收入变化: {first_row['收入变化']:+,.2f} 元 ({first_row['变化率']*100:+.2f}%)")

                    click.echo(f"\n  因子贡献:")
                    for _, row in dept_df.iterrows():
                        if row['因子类型'] == '合计':
                            continue
                        pct_str = f"({row['贡献占比(%)']:+.2f}%)" if abs(row['贡献占比(%)']) < 200 else ""
                        click.echo(f"    {row['因子类型']}: {row['因子贡献']:+,.2f} 元 {pct_str}")

                    # 验证状态
                    if first_row.get('验证通过', False):
                        click.echo(f"  ✓ 验证通过")
                    else:
                        click.echo(f"  ⚠ 验证未通过")

                # 输出合计
                total_rows = df[df['科室编码'] == 'TOTAL']
                if len(total_rows) > 0:
                    total_row = total_rows.iloc[0]
                    click.echo(f"\n{'=' * 80}")
                    click.echo(f"全部科室合计")
                    click.echo(f"  基准期收入: {total_row['基准期收入']:,.2f} 元")
                    click.echo(f"  对比期收入: {total_row['对比期收入']:,.2f} 元")
                    click.echo(f"  收入变化: {total_row['收入变化']:+,.2f} 元 ({total_row['变化率']*100:+.2f}%)")
                    click.echo(f"  DRG权重因子: {total_row['DRG权重因子贡献']:+,.2f} 元")
                    click.echo(f"  服务量因子: {total_row['服务量因子贡献']:+,.2f} 元")
                    click.echo(f"  病种结构因子: {total_row['病种结构因子贡献']:+,.2f} 元")
                    click.echo(f"  残差/交互项: {total_row['残差贡献']:+,.2f} 元")
            else:
                # 汇总格式
                click.echo(df.to_string(index=False))

        click.echo("")
        click.echo(f"[完成] 归因分析成功")

        # 第六步：残差诊断（如果启用）
        if residuals:
            click.echo("")
            click.echo(f"{'=' * 60}")
            click.echo(f"残差诊断报告")
            click.echo(f"{'=' * 60}")

            try:
                diagnostics = ResidualDiagnostics()
                residual_df = diagnostics.compute_residuals(
                    baseline_df, current_df, result
                )

                # 识别异常值
                outliers = diagnostics.identify_outliers(threshold_sigma=2.0)
                summary_stats = diagnostics.get_summary_statistics()

                click.echo(f"\n残差统计:")
                click.echo(f"  样本数: {summary_stats['count']}")
                click.echo(f"  均值: {summary_stats['mean']:+,.2f} 元")
                click.echo(f"  标准差: {summary_stats['std']:,.2f} 元")
                click.echo(f"  最小值: {summary_stats['min']:+,.2f} 元")
                click.echo(f"  最大值: {summary_stats['max']:+,.2f} 元")
                click.echo(f"  异常值数量: {summary_stats['outliers_count']} ({summary_stats['outliers_pct']:.1f}%)")

                # 输出异常值列表
                if not outliers.empty:
                    click.echo(f"\n异常科室（|z| > 2σ）:")
                    for _, row in outliers.iterrows():
                        click.echo(
                            f"  {row['dept_name']} ({row['dept_code']}): "
                            f"残差 {row['residual']:+,.2f} 元 "
                            f"(z={row['z_score']:+.2f}, 占比 {row['residual_pct']:+.1f}%)"
                        )
                else:
                    click.echo(f"\n未发现异常值（所有科室残差均在 ±2σ 范围内）")

                # 生成残差分布图
                if residuals_output:
                    diagnostics.plot_residuals(output_path=residuals_output)
                    click.echo(f"\n[OK] 残差分布图已保存: {residuals_output}")

                # 导出残差 CSV
                residual_csv_path = residuals_output.replace('.png', '_residual.csv') if residuals_output else None
                if residual_csv_path:
                    diagnostics.to_csv(residual_csv_path)
                    click.echo(f"[OK] 残差数据已导出: {residual_csv_path}")

            except ResidualDiagnosticsError as e:
                click.echo(f"  ⚠ 残差诊断失败: {str(e)}", err=True)
            except Exception as e:
                click.echo(f"  ⚠ 残差诊断异常: {str(e)}", err=True)

        # 第七步：Excel 导出
        if excel:
            click.echo("")
            click.echo(f"{'=' * 60}")
            click.echo(f"Excel 导出")
            click.echo(f"{'=' * 60}")

            try:
                exporter = ExcelExporter()
                include_residuals = residuals
                residual_result_for_export = None

                if include_residuals:
                    residual_result_for_export = {
                        'baseline_month': baseline,
                        'current_month': current,
                        'residuals': diagnostics.to_dict() if 'diagnostics' in dir() else []
                    }

                exporter.export_to_excel(
                    result,
                    excel,
                    include_residuals=include_residuals,
                    residual_result=residual_result_for_export
                )
                click.echo(f"[OK] Excel 已导出: {excel}")

            except ExcelExporterError as e:
                click.echo(f"  ⚠ Excel 导出失败: {str(e)}", err=True)
            except Exception as e:
                click.echo(f"  ⚠ Excel 导出异常: {str(e)}", err=True)

    except CLIError as e:
        click.echo(f"[ERROR] {str(e)}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"[ERROR] 未知错误: {str(e)}", err=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)


@cli.command()
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    callback=find_data_dir,
    help="数据目录路径"
)
def list_depts(data_dir):
    """
    列出所有可用科室
    """
    try:
        if data_dir is None:
            data_dir = get_data_dir_from_config()

        loader = DataLoader(data_dir)

        try:
            income_df = loader.load_income_data()
            dept_info_df = loader.load_dept_info()
        except DataValidationError as e:
            click.echo(f"[ERROR] 数据加载失败: {str(e)}", err=True)
            sys.exit(1)

        cleaner = DataCleaner()
        merged_df = cleaner.merge_data(income_df, loader.load_drg_weights(), dept_info_df)
        depts = cleaner.get_dept_list(merged_df)

        click.echo(f"{'=' * 60}")
        click.echo(f"可用科室列表")
        click.echo(f"{'=' * 60}")

        for dept in depts:
            click.echo(f"  {dept['dept_code']}\t{dept['dept_name']}\t({dept.get('dept_type', '未知')})")

        click.echo(f"\n共 {len(depts)} 个科室")

    except Exception as e:
        click.echo(f"[ERROR] {str(e)}", err=True)
        sys.exit(1)


@cli.command()
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    callback=find_data_dir,
    help="数据目录路径"
)
def list_months(data_dir):
    """
    列出所有可用月份
    """
    try:
        if data_dir is None:
            data_dir = get_data_dir_from_config()

        loader = DataLoader(data_dir)

        try:
            income_df = loader.load_income_data()
        except DataValidationError as e:
            click.echo(f"[ERROR] 数据加载失败: {str(e)}", err=True)
            sys.exit(1)

        cleaner = DataCleaner()
        months = cleaner.get_available_months(income_df)

        click.echo(f"{'=' * 60}")
        click.echo(f"可用月份列表")
        click.echo(f"{'=' * 60}")

        for month in months:
            click.echo(f"  {month}")

        click.echo(f"\n共 {len(months)} 个月份")

    except Exception as e:
        click.echo(f"[ERROR] {str(e)}", err=True)
        sys.exit(1)


# ------------------------------------------------------------------
# 批量分析命令：--all-months
# ------------------------------------------------------------------

@cli.command(name="analyze-all")
@click.option(
    "--baseline-start",
    help="起始基准月份（格式：YYYYMM，如 202501）"
)
@click.option(
    "--baseline-end",
    help="结束基准月份（格式：YYYYMM，如 202512）"
)
@click.option(
    "--dept",
    "--dept-code",
    "-d",
    multiple=True,
    help="科室代码（可指定多个，默认分析所有科室）"
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="输出 CSV 文件路径"
)
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    callback=find_data_dir,
    help="数据目录路径"
)
def analyze_all_months(
    baseline_start,
    baseline_end,
    dept,
    output,
    data_dir
):
    """
    遍历指定期间的所有月份两两对比，输出汇总报告

    若不指定 --baseline-start 和 --baseline-end，则遍历数据中所有相邻月份对。
    """
    try:
        dept_codes = list(dept) if dept else None

        click.echo(f"{'=' * 60}")
        click.echo(f"批量归因分析（遍历月份两两对比）")
        click.echo(f"{'=' * 60}")

        if data_dir is None:
            data_dir = get_data_dir_from_config()

        # 加载数据
        click.echo("正在加载数据...")
        loader = DataLoader(data_dir)
        income_df = loader.load_income_data()
        drg_df = loader.load_drg_weights()
        dept_info_df = loader.load_dept_info()

        cleaner = DataCleaner()
        cleaned_income = cleaner.clean_income_data(income_df)
        merged_df = cleaner.merge_data(cleaned_income, drg_df, dept_info_df)
        available_months = sorted(cleaner.get_available_months(merged_df))

        if len(available_months) < 2:
            click.echo("[ERROR] 数据月份少于2个，无法进行对比", err=True)
            sys.exit(1)

        click.echo(f"  可用月份: {', '.join(available_months)}")

        # 确定要对比的月份对
        if baseline_start and baseline_end:
            # 筛选指定期间的月份
            month_pairs = []
            for i, m in enumerate(available_months):
                if baseline_start <= m <= baseline_end:
                    if i + 1 < len(available_months):
                        next_m = available_months[i + 1]
                        if next_m <= baseline_end:
                            month_pairs.append((m, next_m))
        else:
            # 所有相邻月份对
            month_pairs = [(available_months[i], available_months[i+1])
                          for i in range(len(available_months) - 1)]

        if not month_pairs:
            click.echo("[ERROR] 没有可对比的月份对", err=True)
            sys.exit(1)

        click.echo(f"  共 {len(month_pairs)} 个月份对需对比")

        # 执行批量分析
        engine = AttributionEngine()
        formatter = LedgerFormatter()
        all_results = []

        for baseline, current in month_pairs:
            click.echo(f"\n正在分析: {baseline} → {current}")

            try:
                baseline_df, current_df = cleaner.get_period_comparison(
                    merged_df, baseline, current, dept_codes
                )
                result = engine.analyze(baseline_df, current_df, baseline, current)
                all_results.append(result)
            except Exception as e:
                click.echo(f"  ⚠ 分析失败: {str(e)}")
                continue

        if not all_results:
            click.echo("[ERROR] 所有月份对比均失败", err=True)
            sys.exit(1)

        # 输出汇总报告
        click.echo(f"\n{'=' * 80}")
        click.echo(f"批量分析汇总报告")
        click.echo(f"{'=' * 80}")

        # 计算所有期间的总体统计
        total_baseline = 0.0
        total_current = 0.0
        total_change = 0.0
        total_weight = 0.0
        total_volume = 0.0
        total_mix = 0.0
        total_residual = 0.0

        for result in all_results:
            for dept_data in result['departments'].values():
                total_baseline += dept_data.get('baseline_income', 0)
                total_current += dept_data.get('current_income', 0)
                total_change += dept_data.get('absolute_change', 0)
                factors = dept_data.get('factors', {})
                total_weight += factors.get('weight_factor', 0)
                total_volume += factors.get('volume_factor', 0)
                total_mix += factors.get('mix_factor', 0)
                total_residual += factors.get('residual', 0)

        click.echo(f"\n总体统计（{len(all_results)} 个期间）:")
        click.echo(f"  基准期累计收入: {total_baseline:,.2f} 元")
        click.echo(f"  对比期累计收入: {total_current:,.2f} 元")
        click.echo(f"  累计收入变化: {total_change:+,.2f} 元")
        if total_baseline != 0:
            click.echo(f"  总体变化率: {total_change/total_baseline*100:+.2f}%")

        click.echo(f"\n因子贡献汇总:")
        click.echo(f"  DRG权重因子: {total_weight:+,.2f} 元")
        click.echo(f"  服务量因子: {total_volume:+,.2f} 元")
        click.echo(f"  病种结构因子: {total_mix:+,.2f} 元")
        click.echo(f"  残差/交互项: {total_residual:+,.2f} 元")

        total_factor = total_weight + total_volume + total_mix + total_residual
        click.echo(f"  因子合计: {total_factor:+,.2f} 元")
        click.echo(f"  验证差值: {total_change - total_factor:,.2f} 元")

        # 按期间列出
        click.echo(f"\n各期间明细:")
        for result in all_results:
            baseline_m = result.get('baseline_month', '')
            current_m = result.get('current_month', '')
            period_change = 0.0
            for dept_data in result['departments'].values():
                period_change += dept_data.get('absolute_change', 0)
            click.echo(f"  {baseline_m}→{current_m}: 收入变化 {period_change:+,.2f} 元")

        # 导出 CSV
        if output:
            comparison_df = formatter.format_horizontal_comparison(all_results)
            comparison_df.to_csv(output, index=False, encoding='utf-8-sig')
            click.echo(f"\n[OK] CSV 已导出: {output}")

        click.echo(f"\n[完成] 批量分析成功（共 {len(all_results)} 个期间）")

    except Exception as e:
        click.echo(f"[ERROR] {str(e)}", err=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)


# ------------------------------------------------------------------
# 趋势分析命令：--trend
# ------------------------------------------------------------------

@cli.command(name="trend")
@click.option(
    "--dept",
    "--dept-code",
    "-d",
    help="科室代码（可选，默认所有科室）"
)
@click.option(
    "--periods",
    "-n",
    type=int,
    default=6,
    help="分析近 N 期趋势（默认6期）"
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="输出 CSV 文件路径"
)
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    callback=find_data_dir,
    help="数据目录路径"
)
def trend(dept, periods, output, data_dir):
    """
    输出各科室近 N 期趋势

    显示科室月度收入变化趋势，便于发现异常波动。
    """
    try:
        if data_dir is None:
            data_dir = get_data_dir_from_config()

        click.echo(f"{'=' * 60}")
        click.echo(f"科室收入趋势分析")
        click.echo(f"{'=' * 60}")
        click.echo(f"分析期数: 近 {periods} 期")

        # 加载数据
        click.echo("正在加载数据...")
        loader = DataLoader(data_dir)
        income_df = loader.load_income_data()
        dept_info_df = loader.load_dept_info()

        cleaner = DataCleaner()
        merged_df = cleaner.merge_data(
            cleaner.clean_income_data(income_df),
            loader.load_drg_weights(),
            dept_info_df
        )

        available_months = sorted(cleaner.get_available_months(merged_df))
        if len(available_months) < 2:
            click.echo("[ERROR] 数据月份少于2个", err=True)
            sys.exit(1)

        # 选取最近 N 期
        recent_months = available_months[-periods:] if periods <= len(available_months) else available_months
        click.echo(f"  选取月份: {', '.join(recent_months)}")

        # 按科室分组统计
        monthly_summary = cleaner.get_monthly_summary(merged_df)

        # 筛选指定科室
        if dept:
            monthly_summary = monthly_summary[monthly_summary['dept_code'] == dept]
            if monthly_summary.empty:
                click.echo(f"[ERROR] 科室 {dept} 无数据", err=True)
                sys.exit(1)

        # 计算趋势数据
        trend_data = []
        for dept_code in monthly_summary['dept_code'].unique():
            dept_monthly = monthly_summary[monthly_summary['dept_code'] == dept_code].copy()
            dept_monthly = dept_monthly.sort_values('month')

            dept_name = dept_monthly['dept_name'].iloc[0] if len(dept_monthly) > 0 else dept_code

            for _, row in dept_monthly.iterrows():
                month = row['month']
                if month in recent_months:
                    # 计算环比变化
                    month_idx = recent_months.index(month)
                    prev_month = recent_months[month_idx - 1] if month_idx > 0 else None

                    prev_income = None
                    if prev_month:
                        prev_row = dept_monthly[dept_monthly['month'] == prev_month]
                        if not prev_row.empty:
                            prev_income = prev_row['income_amount'].iloc[0]

                    change = None
                    change_rate = None
                    if prev_income is not None and prev_income != 0:
                        change = row['income_amount'] - prev_income
                        change_rate = change / prev_income

                    trend_data.append({
                        '科室编码': dept_code,
                        '科室名称': dept_name,
                        '月份': month,
                        '收入': row['income_amount'],
                        '人次': row['patient_count'],
                        '环比变化': change,
                        '环比变化率': change_rate
                    })

        # 输出结果
        click.echo(f"\n{'=' * 80}")
        click.echo(f"趋势分析结果")
        click.echo(f"{'=' * 80}")

        # 按科室显示
        depts_in_data = sorted(set(t['科室编码'] for t in trend_data))
        for dept_code in depts_in_data:
            dept_trend = [t for t in trend_data if t['科室编码'] == dept_code]
            if not dept_trend:
                continue

            dept_name = dept_trend[0]['科室名称']
            click.echo(f"\n科室: {dept_name} ({dept_code})")

            for t in dept_trend:
                change_str = ""
                if t['环比变化'] is not None:
                    change_str = f" 环比 {t['环比变化']:+,.0f} 元 ({t['环比变化率']*100:+.1f}%)" if t['环比变化率'] else ""
                click.echo(f"  {t['月份']}: {t['收入']:>12,.2f} 元  {t['人次']:>5.0f} 人次{change_str}")

        # 导出 CSV
        if output and trend_data:
            trend_df = pd.DataFrame(trend_data)
            trend_df.to_csv(output, index=False, encoding='utf-8-sig')
            click.echo(f"\n[OK] CSV 已导出: {output}")

        click.echo(f"\n[完成] 趋势分析成功")

    except Exception as e:
        click.echo(f"[ERROR] {str(e)}", err=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)


# ------------------------------------------------------------------
# 科室横向对比命令：--compare-depts
# ------------------------------------------------------------------

@cli.command(name="compare-depts")
@click.option(
    "--baseline",
    "-b",
    required=True,
    callback=validate_month,
    help="基准月份（格式：YYYYMM）"
)
@click.option(
    "--current",
    "-c",
    required=True,
    callback=validate_month,
    help="对比月份（格式：YYYYMM）"
)
@click.option(
    "--dept",
    "--dept-code",
    "-d",
    multiple=True,
    help="科室代码（可指定多个，默认所有科室）"
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="输出 CSV 文件路径"
)
@click.option(
    "--data-dir",
    type=click.Path(exists=True),
    callback=find_data_dir,
    help="数据目录路径"
)
def compare_depts(baseline, current, dept, output, data_dir):
    """
    科室间横向对比

    在指定月份区间内，对比各科室的收入、因子贡献等指标。
    """
    try:
        dept_codes = list(dept) if dept else None

        click.echo(f"{'=' * 60}")
        click.echo(f"科室横向对比分析")
        click.echo(f"{'=' * 60}")
        click.echo(f"基准月: {baseline}")
        click.echo(f"对比月: {current}")

        if data_dir is None:
            data_dir = get_data_dir_from_config()

        # 加载数据
        click.echo("正在加载数据...")
        loader = DataLoader(data_dir)
        income_df = loader.load_income_data()
        drg_df = loader.load_drg_weights()
        dept_info_df = loader.load_dept_info()

        cleaner = DataCleaner()
        cleaned_income = cleaner.clean_income_data(income_df)
        merged_df = cleaner.merge_data(cleaned_income, drg_df, dept_info_df)
        available_months = cleaner.get_available_months(merged_df)

        if baseline not in available_months:
            click.echo(f"[ERROR] 基准月 {baseline} 不在数据中", err=True)
            sys.exit(1)
        if current not in available_months:
            click.echo(f"[ERROR] 对比月 {current} 不在数据中", err=True)
            sys.exit(1)

        # 执行归因分析
        engine = AttributionEngine()
        baseline_df, current_df = cleaner.get_period_comparison(
            merged_df, baseline, current, dept_codes
        )
        result = engine.analyze(baseline_df, current_df, baseline, current)

        # 输出横向对比
        click.echo(f"\n{'=' * 80}")
        click.echo(f"科室横向对比结果")
        click.echo(f"{'=' * 80}")

        click.echo(f"\n{'科室':<20} {'基准期收入':>15} {'对比期收入':>15} {'收入变化':>15} {'变化率':>10}")
        click.echo(f"{'-' * 80}")

        comparison_rows = []
        for dept_code, dept_data in sorted(result['departments'].items()):
            dept_name = dept_data.get('dept_name', dept_code)
            baseline_income = dept_data.get('baseline_income', 0)
            current_income = dept_data.get('current_income', 0)
            change = dept_data.get('absolute_change', 0)
            change_rate = dept_data.get('relative_change', 0)

            change_rate_str = f"{change_rate*100:+.1f}%" if change_rate else "N/A"
            click.echo(f"{dept_name:<20} {baseline_income:>15,.2f} {current_income:>15,.2f} {change:>+15,.2f} {change_rate_str:>10}")

            comparison_rows.append({
                '科室编码': dept_code,
                '科室名称': dept_name,
                '基准期收入': baseline_income,
                '对比期收入': current_income,
                '收入变化': change,
                '变化率': change_rate
            })

        # 因子贡献横向对比
        click.echo(f"\n{'科室':<20} {'DRG权重因子':>15} {'服务量因子':>15} {'病种结构因子':>15} {'残差':>15}")
        click.echo(f"{'-' * 80}")

        for dept_code, dept_data in sorted(result['departments'].items()):
            dept_name = dept_data.get('dept_name', dept_code)
            factors = dept_data.get('factors', {})

            # 更新 comparison_rows
            for row in comparison_rows:
                if row['科室编码'] == dept_code:
                    row['DRG权重因子'] = factors.get('weight_factor', 0)
                    row['服务量因子'] = factors.get('volume_factor', 0)
                    row['病种结构因子'] = factors.get('mix_factor', 0)
                    row['残差'] = factors.get('residual', 0)
                    break

            click.echo(f"{dept_name:<20} "
                      f"{factors.get('weight_factor', 0):>+15,.2f} "
                      f"{factors.get('volume_factor', 0):>+15,.2f} "
                      f"{factors.get('mix_factor', 0):>+15,.2f} "
                      f"{factors.get('residual', 0):>+15,.2f}")

        # 导出 CSV
        if output:
            comparison_df = pd.DataFrame(comparison_rows)
            comparison_df.to_csv(output, index=False, encoding='utf-8-sig')
            click.echo(f"\n[OK] CSV 已导出: {output}")

        click.echo(f"\n[完成] 科室横向对比成功")

    except Exception as e:
        click.echo(f"[ERROR] {str(e)}", err=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    cli()