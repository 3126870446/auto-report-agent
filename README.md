# Auto Report Agent

An automated report generation and distribution system built on an agent-based pipeline architecture. It fetches data from databases, cleans and transforms it, generates HTML reports with KPIs and interactive charts, and delivers them via push channels (e.g. WeChat Work webhooks).

## Quick Start

### Install

```bash
pip install -r requirements.txt
```

### Run with Demo Data

Generate a demo SQLite database and run the daily sales report:

```bash
python main.py --demo --report daily_sales --open
```

- `--demo` initializes `demo/demo.db` with 30 days of sample order data.
- `--report daily_sales` runs the report defined in `config/reports/daily_sales.yaml`.
- `--open` opens the generated HTML report in your default browser.

### Run with a Real Database

1. Edit `config/databases.yaml` to add your database connection:

```yaml
connections:
  my_db:
    type: mysql
    url: "mysql+pymysql://user:pass@host:3306/mydb"
```

2. Create or edit a report config in `config/reports/` (see `config/reports/daily_sales.yaml` for an example).

3. Run:

```bash
python main.py --report daily_sales
```

### Schedule Reports

Start the scheduler service to run reports on their configured cron schedules:

```bash
python main.py --serve
```

The scheduler reads all `*.yaml` files from `config/reports/`, parses the `schedule` field (5-field cron expression), and runs each report automatically. Timezone is set to `Asia/Shanghai`.

## Project Structure

| Path | Description |
|------|-------------|
| `main.py` | CLI entry point (`--report`, `--demo`, `--serve`, `--open`) |
| `orchestrator.py` | `PipelineOrchestrator` -- chains agents into a pipeline |
| `agents/base.py` | `BaseAgent` abstract class and `PipelineContext` dict |
| `agents/data_fetcher.py` | Executes SQL queries against configured databases |
| `agents/data_cleaner.py` | Applies cleaning rules (fillna, cast_type, clip_outliers, etc.) |
| `agents/report_generator.py` | Computes KPIs, renders PyEcharts charts, produces HTML reports |
| `agents/push_sender.py` | Delivers reports via push channels (WeChat Work webhook) |
| `scheduler/scheduler.py` | APScheduler-based cron scheduler for report pipelines |
| `demo/init_demo_db.py` | Generates a demo SQLite database with sample order data |
| `utils/config.py` | YAML loading and template variable helpers |
| `utils/db_engine.py` | SQLAlchemy engine creation and caching |
| `utils/logger.py` | Rotating file + console logger setup |
| `utils/exceptions.py` | Custom exception hierarchy |
| `config/databases.yaml` | Database connection definitions |
| `config/push_channels.yaml` | Push channel definitions (e.g. WeChat Work webhook URL) |
| `config/reports/*.yaml` | Report configurations (data sources, KPIs, charts, schedule) |
| `templates/report.html.j2` | Jinja2 HTML report template |
| `tests/` | Unit and integration tests |

## How to Add a New Report

1. Create a YAML file in `config/reports/`, for example `config/reports/weekly_inventory.yaml`:

```yaml
report_name: "Weekly Inventory Report"
schedule: "0 9 * * 1"   # Every Monday at 9:00 AM

data_sources:
  - name: inventory_summary
    database: my_db
    sql_template: |
      SELECT product_name, SUM(quantity) as total_qty
      FROM inventory
      WHERE warehouse = '{{ region }}'
      GROUP BY product_name

cleaning_rules: {}

kpis:
  - name: "Total Items"
    source: inventory_summary
    column: total_qty
    aggregation: sum

charts:
  - type: bar
    title: "Inventory by Product"
    source: inventory_summary
    x: product_name
    y: total_qty

push:
  channel: wechat_work
```

2. Add the database connection to `config/databases.yaml` if not already present.

3. Run manually: `python main.py --report weekly_inventory`

4. For scheduled execution, restart the scheduler: `python main.py --serve`

## How to Add a New Push Channel

1. Edit `config/push_channels.yaml` and add a new channel entry:

```yaml
channels:
  wechat_work:
    type: wechat_work
    webhook_url: "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=YOUR_KEY"
  my_webhook:
    type: webhook
    url: "https://hooks.example.com/report"
```

2. Reference the channel name in your report config:

```yaml
push:
  channel: my_webhook
```

3. If the channel type is not yet supported by `PushSender`, add a handler method in `agents/push_sender.py` and register it in the `execute()` dispatch logic.
