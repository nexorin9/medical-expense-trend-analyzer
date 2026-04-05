# MedicalExpenseTrendAnalyzer

Department-level medical revenue attribution analyzer — decomposes monthly revenue changes into DRG weight factors, service volume factors, and case-mix structure factors, outputting an attribution ledger for precise management decisions by the Dean's office and finance department.

## Features

- **Attribution Decomposition**: Decomposes monthly department revenue changes into DRG weight factors, service volume factors, and case-mix structure factors
- **Multiple Regression**: Uses statistical regression models to quantify the contribution ratio of each factor
- **Residual Diagnostics**: Identifies abnormal department-month combinations and flags data quality issues
- **Dual-Mode Usage**:
  - **CLI Mode**: Quick analysis via command line with CSV report output
  - **Web Mode**: Flask API + visualization interface for interactive analysis
- **Formatted Output**: Ledger-style tables conforming to hospital finance reporting conventions
- **Data Export**: Supports CSV and Excel multi-format export

## Tech Stack

- Python 3.11+
- pandas: Data processing
- statsmodels / scikit-learn: Regression analysis
- Click: CLI command line
- Flask: Web API
- Chart.js: Visualization charts

## Installation

```bash
# Clone the project
git clone <repository-url>
cd medical-expense-trend-analyzer

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows

# Install dependencies
pip install -e .
```

## Usage

### CLI Mode

```bash
# Basic analysis (compare two months)
python -m src.cli analyze --baseline 202501 --current 202502

# Analyze specific department
python -m src.cli analyze --baseline 202501 --current 202502 --dept D001

# Output to CSV file
python -m src.cli analyze --baseline 202501 --current 202502 --output result.csv

# Batch multi-period analysis
python -m src.cli analyze --baseline 202501 --current 202512 --all-months

# Trend analysis
python -m src.cli analyze --trend 6

# Residual diagnostics report
python -m src.cli analyze --baseline 202501 --current 202502 --residuals
```

### Web Mode

```bash
# Start web service
python run_web.py

# Visit http://localhost:5000 for the visualization interface
```

### API Endpoints

- `POST /api/analyze` - Perform attribution analysis
- `GET /api/depts` - Get department list
- `GET /api/depts/<code>/trend` - Get department trend data
- `GET /api/export/excel` - Export Excel report
- `GET /health` - Health check

## Data Format

### Department Income Table (income_data.csv)

| Field | Type | Description |
|-------|------|-------------|
| dept_code | str | Department code |
| dept_name | str | Department name |
| month | str | Month (YYYYMM) |
| drg_code | str | DRG code |
| patient_count | int | Patient count |
| revenue | float | Revenue (CNY) |

### DRG Weight Table (drg_weights.csv)

| Field | Type | Description |
|-------|------|-------------|
| drg_code | str | DRG code |
| drg_name | str | DRG name |
| mdc | str | MDC group |
| weight | float | Weight value |

### Department Info Table (dept_info.csv)

| Field | Type | Description |
|-------|------|-------------|
| dept_code | str | Department code |
| dept_name | str | Department name |
| dept_type | str | Department type |

## Attribution Analysis Description

This tool uses **Index Decomposition Analysis** to decompose department revenue changes into:

1. **DRG Weight Factor**: Revenue changes due to DRG weight adjustments
2. **Service Volume Factor**: Revenue changes due to changes in patient volume
3. **Case-Mix Structure Factor**: Revenue changes due to changes in DRG case distribution
4. **Residual/Interaction Term**: Unexplained residual changes from the above three factors

## Project Structure

```
medical-expense-trend-analyzer/
├── src/
│   ├── __init__.py
│   ├── data_loader.py       # Data loading module
│   ├── data_cleaner.py      # Data cleaning module
│   ├── attribution_engine.py # Attribution analysis engine
│   ├── regression_engine.py  # Regression decomposition engine
│   ├── ledger_formatter.py   # Ledger formatting output
│   ├── residual_diagnostics.py # Residual diagnostics
│   ├── exporter.py          # Excel export
│   ├── config.py            # Configuration management
│   ├── logger.py            # Logging
│   ├── cli.py               # CLI entry point
│   └── web_api.py           # Flask Web API
├── templates/
│   └── index.html           # Web frontend page
├── data/
│   ├── income_data.csv      # Department income data
│   ├── drg_weights.csv     # DRG weight data
│   └── dept_info.csv       # Department info data
├── tests/
│   ├── test_data_loader.py
│   ├── test_attribution_engine.py
│   ├── test_ledger_formatter.py
│   ├── test_cli_integration.py
│   └── test_web_api.py
├── run_web.py               # Web service startup script
├── pyproject.toml           # Project configuration
├── .gitignore
├── README.md
└── buymeacoffee.png         # Donation image
```

## Configuration

Can be configured via `.env` or `config.json`:

```bash
# .env example
DATA_PATH=data
DEFAULT_OUTPUT_FORMAT=csv
LOG_LEVEL=INFO
```

## FAQ

**Q: What to do if the regression model R² is low?**
A: A low R² indicates other factors affecting revenue. It is recommended to check data quality or consider adding more explanatory variables (such as department level, seasonal factors, etc.).

**Q: How to handle cases where service volume is zero?**
A: The program automatically skips records with zero service volume to avoid division by zero errors.
