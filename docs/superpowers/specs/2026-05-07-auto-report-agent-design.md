# Automated Data Report Generation Agent - Design Spec

## Overview

A Python-based system that automates daily business report generation through 4 sequential agents: data fetching, cleaning, report generation, and push delivery. Driven entirely by YAML configuration, requiring zero code changes for new reports.

**Target user**: Business analysts who currently spend hours manually pulling data and building reports.

**Primary use case**: Daily sales report generated at 8 AM, delivered to WeChat Work group with interactive HTML charts.

## Architecture

### Approach: Linear Pipeline

4 agents execute sequentially. An Orchestrator reads YAML config, instantiates each agent, and passes a `PipelineContext` through the chain.

```
[YAML Config] → Orchestrator → DataFetcher → DataCleaner → ReportGenerator → PushSender
                  (main.py)     DataFrame      DataFrame       HTML         WeChat Work
```

Each agent inherits `BaseAgent` and implements `execute(context: PipelineContext) -> PipelineContext`.

**PipelineContext structure**:
```python
{
    "report_config": dict,       # Parsed report YAML
    "params": dict,              # Template variables (today, yesterday, etc.)
    "data": dict[str, DataFrame],# Keyed by data_source.name
    "report_path": str,          # Output HTML file path
    "kpis": dict,                # Computed KPI values
    "push_result": dict,         # Push delivery status
}
```

### Why Linear Pipeline over DAG / Event-Driven

- Daily reports are single-flow; no parallelism needed
- Local-first development; no external dependencies (Redis, RabbitMQ)
- Simple to debug; step-through execution
- Modular via abstract base classes; upgrade path to DAG if needed later

## Project Structure

```
auto-report-agent/
├── config/
│   ├── settings.yaml              # Global: logging, scheduler
│   ├── databases.yaml             # DB connection strings
│   ├── reports/                   # Per-report YAML configs
│   │   └── daily_sales.yaml
│   └── push_channels.yaml         # WeChat Work webhook
├── agents/
│   ├── base.py                    # BaseAgent ABC
│   ├── data_fetcher.py            # Agent 1: SQL execution
│   ├── data_cleaner.py            # Agent 2: cleaning rules
│   ├── report_generator.py        # Agent 3: PyEcharts + Jinja2
│   └── push_sender.py             # Agent 4: WeChat Work webhook
├── templates/
│   └── report.html.j2             # Jinja2 HTML report template
├── scheduler/
│   └── scheduler.py               # APScheduler wrapper
├── utils/
│   ├── logger.py                  # Logging with file rotation
│   ├── db_engine.py               # SQLAlchemy engine factory
│   └── exceptions.py              # Custom exceptions
├── demo/
│   ├── init_demo_db.py            # Create SQLite demo DB
│   └── demo_data.sql              # 30 days of mock data
├── output/                        # Generated HTML reports
├── main.py                        # Entry point
├── requirements.txt
└── README.md
```

## Agent Specifications

### Agent 1: DataFetcher

**Input**: Report YAML config with `data_sources` list
**Output**: `PipelineContext` with `data: dict[str, DataFrame]`

- Creates SQLAlchemy engines via `db_engine.py` (connection pooling)
- SQL templates use Jinja2 variables: `{{ today }}`, `{{ yesterday }}`, `{{ start_date }}`, `{{ end_date }}`
- Executes parameterized queries via `pd.read_sql()`
- Returns DataFrames keyed by `data_source.name`

### Agent 2: DataCleaner

**Input**: `PipelineContext` with raw DataFrames
**Output**: `PipelineContext` with cleaned DataFrames

Declarative cleaning rules per column:

| Action | Description |
|--------|-------------|
| `fillna` | Replace nulls with specified value |
| `cast_type` | Force type conversion (int, float, str, datetime) |
| `clip_outliers` | IQR-based outlier capping |
| `drop_duplicates` | Remove duplicate rows |
| `rename_columns` | Column renaming map |

### Agent 3: ReportGenerator

**Input**: `PipelineContext` with cleaned DataFrames
**Output**: `PipelineContext` with `report_path: str`

**KPI calculation**:
- Aggregation functions: `sum`, `mean`, `count`, `max`, `min`
- Comparison: `compare: yesterday` computes percentage change
- Format strings: `¥{:,.2f}`, `{:.1%}`

**Charts (PyEcharts)**:
- `line` — trend charts (7-day, 30-day)
- `bar` — ranking charts (top products, top regions)
- `pie` — composition charts (category breakdown)
- `kpi_card` — big number display with change indicator

**Output**: Single self-contained HTML file (JS/CSS inlined via PyEcharts `render_embed()`)

### Agent 4: PushSender

**Input**: `PipelineContext` with `report_path` and KPI summary
**Output**: `PipelineContext` with `push_result: dict`

- WeChat Work robot webhook (POST JSON)
- Markdown message format with KPI summary + report link
- Report served via Python built-in `http.server` (no extra dependency); the report HTML file path is converted to a `file://` URL for local use or a temporary HTTP URL for webhook access
- Non-blocking: push failure logged but does not abort pipeline

## Configuration Schema

### databases.yaml

```yaml
connections:
  main_db:
    type: postgresql
    url: "postgresql://user:pass@localhost:5432/mydb"
  analytics_db:
    type: mysql
    url: "mysql+pymysql://user:pass@localhost:3306/analytics"
```

### Report YAML (daily_sales.yaml)

```yaml
report_name: "Daily Sales Report"
schedule: "0 8 * * *"
data_sources:
  - name: sales_summary
    database: main_db
    sql_template: |
      SELECT DATE(created_at) as dt, COUNT(*) as order_count,
             SUM(amount) as total_amount, AVG(amount) as avg_amount
      FROM orders
      WHERE created_at >= '{{ start_date }}' AND created_at < '{{ end_date }}'
      GROUP BY DATE(created_at)
    params:
      start_date: "{{ yesterday }}"
      end_date: "{{ today }}"
cleaning_rules:
  sales_summary:
    - column: total_amount
      action: fillna
      value: 0
    - column: order_count
      action: cast_type
      dtype: int
kpis:
  - name: "Orders"
    source: sales_summary
    column: order_count
    aggregation: sum
    compare: yesterday
  - name: "GMV"
    source: sales_summary
    column: total_amount
    aggregation: sum
    format: "¥{:,.2f}"
    compare: yesterday
charts:
  - type: line
    title: "7-Day GMV Trend"
    source: sales_summary
    x: dt
    y: total_amount
    days: 7
  - type: bar
    title: "Top 10 Products"
    source: top_products
    x: product_name
    y: revenue
push:
  channel: wechat_work
  message_template: kpi_summary.md.j2
```

### push_channels.yaml

```yaml
channels:
  wechat_work:
    type: wechat_work
    webhook_url: "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=YOUR_KEY"
  email:
    type: email
    smtp_host: "smtp.example.com"
    smtp_port: 587
    from: "report@example.com"
    to: ["team@example.com"]
```

## Demo Plan

1. `demo/init_demo_db.py` creates SQLite DB with:
   - `orders` table: 30 days, ~1000 rows (random amounts, products, regions)
   - `order_items` table: ~3000 rows linked to orders
2. `databases.yaml` demo entry points to SQLite file
3. `python main.py --report daily_sales --demo` runs full pipeline, opens HTML in browser
4. No external database needed for demo

## Technology Stack

| Component | Choice | Rationale |
|-----------|--------|-----------|
| DB Connection | SQLAlchemy | Unified interface for MySQL + PostgreSQL |
| Data Processing | pandas | Mature DataFrame ecosystem |
| Visualization | PyEcharts | Native HTML/JS, Chinese-friendly charts |
| HTML Template | Jinja2 | Python standard, PyEcharts compatible |
| Scheduling | APScheduler | Lightweight, no external deps, cron support |
| Logging | Python logging | Standard library, file rotation built-in |
| Config | PyYAML | YAML readability for business users |

## Error Handling

- Each agent logs INFO on start/complete with duration
- Exceptions logged at ERROR with full traceback
- Logs written to `logs/` with daily rotation (30-day retention)
- Push failures are non-fatal: logged, pipeline continues
- Database connection failures: retry 3 times with exponential backoff

## Extension Points

- `BaseAgent` ABC: new agents implement `execute(context) -> context`
- `BasePushChannel` ABC: new channels implement `send(message)`
- New DB types: just add SQLAlchemy connection string
- New chart types: add to `ReportGenerator._chart_registry`

## Out of Scope (v1)

- Web UI for report management
- User authentication / RBAC
- Real-time streaming data
- PDF export (future enhancement)
- DingTalk / Feishu push (future enhancement, same ABC)
