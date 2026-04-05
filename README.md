# MedicalExpenseTrendAnalyzer

科室医疗收入归因分析器——将科室月度收入变化分解为DRG权重因子、服务量因子、病种结构因子，输出归因台账（Ledger），供院长办和财务精准管理决策。

## 功能特性

- **归因分解**：将科室月度收入变化分解为 DRG 权重因子、服务量因子、病种结构因子
- **多元回归**：使用统计回归模型量化各因子贡献比例
- **残差诊断**：识别异常科室月份组合，标记数据质量问题
- **双模式使用**：
  - **CLI 模式**：通过命令行快速分析，输出 CSV 报告
  - **Web 模式**：Flask API + 可视化界面，支持交互式分析
- **格式化输出**：台账式表格（Ledger），符合医院财务汇报习惯
- **数据导出**：支持 CSV、Excel 多格式导出

## 技术栈

- Python 3.11+
- pandas：数据处理
- statsmodels / scikit-learn：回归分析
- Click：CLI 命令行
- Flask：Web API
- Chart.js：可视化图表

## 安装

```bash
# 克隆项目
git clone <repository-url>
cd medical-expense-trend-analyzer

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
.\venv\Scripts\activate  # Windows

# 安装依赖
pip install -e .
```

## 使用方法

### CLI 模式

```bash
# 基础分析（对比两个月份）
python -m src.cli analyze --baseline 202501 --current 202502

# 指定科室分析
python -m src.cli analyze --baseline 202501 --current 202502 --dept D001

# 输出到 CSV 文件
python -m src.cli analyze --baseline 202501 --current 202502 --output result.csv

# 批量多期分析
python -m src.cli analyze --baseline 202501 --current 202512 --all-months

# 趋势分析
python -m src.cli analyze --trend 6

# 残差诊断报告
python -m src.cli analyze --baseline 202501 --current 202502 --residuals
```

### Web 模式

```bash
# 启动 Web 服务
python run_web.py

# 访问 http://localhost:5000 使用可视化界面
```

### API 接口

- `POST /api/analyze` - 执行归因分析
- `GET /api/depts` - 获取科室列表
- `GET /api/depts/<code>/trend` - 获取科室趋势数据
- `GET /api/export/excel` - 导出 Excel 报告
- `GET /health` - 健康检查

## 数据格式

### 科室收入表 (income_data.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| dept_code | str | 科室编码 |
| dept_name | str | 科室名称 |
| month | str | 月份（YYYYMM） |
| drg_code | str | DRG 代码 |
| patient_count | int | 人次 |
| revenue | float | 收入金额（元） |

### DRG 权重表 (drg_weights.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| drg_code | str | DRG 代码 |
| drg_name | str | DRG 名称 |
| mdc | str | MDC 分组 |
| weight | float | 权重值 |

### 科室信息表 (dept_info.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| dept_code | str | 科室编码 |
| dept_name | str | 科室名称 |
| dept_type | str | 科室类型 |

## 归因分析说明

本工具采用 **因素分解法（Index Decomposition Analysis）** 将科室收入变化分解为：

1. **DRG 权重因子**：由于 DRG 权重调整导致的收入变化
2. **服务量因子**：由于患者人次变化导致的收入变化
3. **病种结构因子**：由于 DRG 病种分布变化导致的收入变化
4. **残差/交互项**：上述三个因子未能解释的剩余变化

## 项目结构

```
medical-expense-trend-analyzer/
├── src/
│   ├── __init__.py
│   ├── data_loader.py       # 数据加载模块
│   ├── data_cleaner.py      # 数据清洗模块
│   ├── attribution_engine.py # 归因分析引擎
│   ├── regression_engine.py  # 回归分解引擎
│   ├── ledger_formatter.py   # 台账格式化输出
│   ├── residual_diagnostics.py # 残差诊断
│   ├── exporter.py          # Excel 导出
│   ├── config.py            # 配置管理
│   ├── logger.py            # 日志记录
│   ├── cli.py               # CLI 入口
│   └── web_api.py           # Flask Web API
├── templates/
│   └── index.html           # Web 前端页面
├── data/
│   ├── income_data.csv      # 科室收入数据
│   ├── drg_weights.csv     # DRG 权重数据
│   └── dept_info.csv       # 科室信息数据
├── tests/
│   ├── test_data_loader.py
│   ├── test_attribution_engine.py
│   ├── test_ledger_formatter.py
│   ├── test_cli_integration.py
│   └── test_web_api.py
├── run_web.py               # Web 服务启动脚本
├── pyproject.toml           # 项目配置
├── .gitignore
├── README.md
└── buymeacoffee.png         # 打赏图片
```

## 配置

可通过 `.env` 或 `config.json` 配置：

```bash
# .env 示例
DATA_PATH=data
DEFAULT_OUTPUT_FORMAT=csv
LOG_LEVEL=INFO
```

## 常见问题

**Q: 回归模型 R² 较低怎么办？**
A: R² 较低说明存在其他影响收入的因素，建议检查数据质量，或考虑添加更多解释变量（如科室等级、季节因素等）。

**Q: 如何处理服务量为零的情况？**
A: 程序会自动跳过服务量为零的记录，避免除零错误。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
