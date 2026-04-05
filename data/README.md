# 数据文件说明

本目录包含科室医疗收入归因分析器所需的模拟数据文件。

## 文件列表

### 1. income_data.csv - 科室月度收入数据

记录各科室每月的DRG收入明细。

| 字段 | 类型 | 说明 |
|------|------|------|
| dept_code | string | 科室代码（如 D001） |
| dept_name | string | 科室名称（如 心内科） |
| month | string | 月份（YYYYMM格式，如 202501） |
| drg_code | string | DRG代码（如 DRG001） |
| patient_count | int | 诊疗人次 |
| income_amount | float | 收入金额（元） |

**数据范围**：6个科室 × 12个月 × 4-5个DRG = 约312条记录

### 2. drg_weights.csv - DRG权重数据

记录各DRG的权重信息。

| 字段 | 类型 | 说明 |
|------|------|------|
| drg_code | string | DRG代码（如 DRG001） |
| drg_name | string | DRG名称（如 慢性心绞痛伴高血压） |
| mdc | string | MDC分类（如 MDCA） |
| weight | float | DRG权重（相对权重） |

**数据范围**：约30个DRG代码

### 3. dept_info.csv - 科室基础信息

记录科室的基础属性。

| 字段 | 类型 | 说明 |
|------|------|------|
| dept_code | string | 科室代码 |
| dept_name | string | 科室名称 |
| dept_type | string | 科室类型（内科/外科） |

**数据范围**：6个科室

## 数据生成逻辑

示例数据设计用于展示三种收入变化因子的差异：

1. **DRG权重变化**：同一DRG在不同期间的权重可能变化（模拟政策调整）
2. **服务量变化**：各科室每月诊疗人次不同
3. **病种结构变化**：各科室的DRG分布不同，体现病种结构差异

## 格式要求

- 所有CSV文件使用UTF-8编码
- 数值字段不包含千分位分隔符
- month字段为6位字符串（YYYYMM）
- income_amount字段为数值类型

## 扩展数据

如需添加更多数据，请确保：

1. month字段在有效范围内（202501-202512）
2. dept_code在dept_info.csv中有定义
3. drg_code在drg_weights.csv中有定义
4. patient_count >= 0
5. income_amount >= 0
