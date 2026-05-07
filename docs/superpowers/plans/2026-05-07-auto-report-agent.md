# Auto Report Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a 4-agent pipeline that auto-fetches data from MySQL/PostgreSQL, cleans it, generates interactive HTML reports with PyEcharts, and pushes to WeChat Work.

**Architecture:** Linear pipeline — Orchestrator reads YAML configs, chains 4 agents (DataFetcher → DataCleaner → ReportGenerator → PushSender) via a shared PipelineContext dict.

**Tech Stack:** Python 3.10+, SQLAlchemy, pandas, PyEcharts, Jinja2, APScheduler, PyYAML

---

## File Map

```
auto-report-agent/
├── config/
│   ├── settings.yaml
│   ├── databases.yaml
│   ├── push_channels.yaml
│   └── reports/
│       └── daily_sales.yaml
├── agents/
│   ├── __init__.py
│   ├── base.py
│   ├── data_fetcher.py
│   ├── data_cleaner.py
│   ├── report_generator.py
│   └── push_sender.py
├── templates/
│   └── report.html.j2
├── scheduler/
│   ├── __init__.py
│   └── scheduler.py
├── utils/
│   ├── __init__.py
│   ├── logger.py
│   ├── db_engine.py
│   └── exceptions.py
├── demo/
│   ├── init_demo_db.py
│   └── demo_data.sql
├── tests/
│   ├── test_data_fetcher.py
│   ├── test_data_cleaner.py
│   ├── test_report_generator.py
│   ├── test_push_sender.py
│   └── test_pipeline.py
├── output/
├── logs/
├── main.py
├── requirements.txt
└── README.md
```

---

### Task 1: Project Scaffolding

**Files:**
- Create: `requirements.txt`
- Create: `utils/__init__.py`, `agents/__init__.py`, `scheduler/__init__.py`
- Create: `config/settings.yaml`, `config/databases.yaml`, `config/push_channels.yaml`
- Create: `config/reports/daily_sales.yaml`
- Create: `.gitignore`

- [ ] **Step 1: Create requirements.txt**

```
SQLAlchemy>=2.0
pandas>=2.0
PyEcharts>=2.0
Jinja2>=3.1
PyYAML>=6.0
APScheduler>=3.10
requests>=2.31
pymysql>=1.1
psycopg2-binary>=2.9
```

- [ ] **Step 2: Create package init files**

```python
# utils/__init__.py
# agents/__init__.py
# scheduler/__init__.py
```

All empty files to make directories importable packages.

- [ ] **Step 3: Create config/settings.yaml**

```yaml
logging:
  level: INFO
  log_dir: logs
  max_bytes: 10485760  # 10MB
  backup_count: 30

scheduler:
  timezone: Asia/Shanghai

output_dir: output
```

- [ ] **Step 4: Create config/databases.yaml**

```yaml
connections:
  demo_db:
    type: sqlite
    url: "sqlite:///demo/demo.db"
```

- [ ] **Step 5: Create config/push_channels.yaml**

```yaml
channels:
  wechat_work:
    type: wechat_work
    webhook_url: "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=YOUR_KEY_HERE"
```

- [ ] **Step 6: Create config/reports/daily_sales.yaml**

```yaml
report_name: "Sales Daily Report"
schedule: "0 8 * * *"

data_sources:
  - name: sales_summary
    database: demo_db
    sql_template: |
      SELECT
        DATE(order_date) as dt,
        COUNT(*) as order_count,
        SUM(amount) as total_amount,
        AVG(amount) as avg_amount
      FROM orders
      WHERE order_date >= '{{ start_date }}'
        AND order_date < '{{ end_date }}'
      GROUP BY DATE(order_date)
    params:
      start_date: "{{ yesterday }}"
      end_date: "{{ today }}"

  - name: top_products
    database: demo_db
    sql_template: |
      SELECT
        product_name,
        SUM(amount) as revenue,
        COUNT(*) as order_count
      FROM orders
      WHERE order_date >= '{{ start_date }}'
        AND order_date < '{{ end_date }}'
      GROUP BY product_name
      ORDER BY revenue DESC
      LIMIT 10
    params:
      start_date: "{{ yesterday }}"
      end_date: "{{ today }}"

cleaning_rules:
  sales_summary:
    - column: total_amount
      action: fillna
      value: 0
    - column: avg_amount
      action: fillna
      value: 0
    - column: order_count
      action: cast_type
      dtype: int
  top_products:
    - column: revenue
      action: fillna
      value: 0

kpis:
  - name: "Today Orders"
    source: sales_summary
    column: order_count
    aggregation: sum
    compare: yesterday
  - name: "Today GMV"
    source: sales_summary
    column: total_amount
    aggregation: sum
    format: "¥{:,.2f}"
    compare: yesterday
  - name: "Avg Order Value"
    source: sales_summary
    column: avg_amount
    aggregation: mean
    format: "¥{:,.2f}"

charts:
  - type: line
    title: "7-Day GMV Trend"
    source: sales_summary
    x: dt
    y: total_amount
    days: 7
  - type: bar
    title: "Top 10 Products by Revenue"
    source: top_products
    x: product_name
    y: revenue
  - type: pie
    title: "Order Share by Product"
    source: top_products
    name_col: product_name
    value_col: order_count

push:
  channel: wechat_work
```

- [ ] **Step 7: Create .gitignore**

```
__pycache__/
*.pyc
*.db
output/
logs/
.env
*.egg-info/
dist/
build/
.venv/
venv/
```

- [ ] **Step 8: Commit**

```bash
git add requirements.txt config/ utils/__init__.py agents/__init__.py scheduler/__init__.py .gitignore
git commit -m "feat: project scaffolding with config files"
```

---

### Task 2: Utils — Logger

**Files:**
- Create: `utils/logger.py`
- Test: `tests/test_logger.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_logger.py
import os
import tempfile
from utils.logger import setup_logger


def test_setup_logger_creates_logger():
    with tempfile.TemporaryDirectory() as tmpdir:
        logger = setup_logger("test_logger", log_dir=tmpdir, level="INFO")
        assert logger.name == "test_logger"
        assert logger.level == 20  # INFO
        assert len(logger.handlers) >= 2  # file + console


def test_logger_writes_to_file():
    with tempfile.TemporaryDirectory() as tmpdir:
        logger = setup_logger("test_file", log_dir=tmpdir, level="DEBUG")
        logger.info("test message")
        for handler in logger.handlers:
            handler.flush()
        log_files = [f for f in os.listdir(tmpdir) if f.endswith(".log")]
        assert len(log_files) >= 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/claudecode && python -m pytest tests/test_logger.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'utils.logger'`

- [ ] **Step 3: Implement logger**

```python
# utils/logger.py
import os
import logging
from logging.handlers import RotatingFileHandler


def setup_logger(
    name: str,
    log_dir: str = "logs",
    level: str = "INFO",
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 30,
) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    if logger.handlers:
        return logger

    os.makedirs(log_dir, exist_ok=True)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        os.path.join(log_dir, f"{name}.log"),
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/claudecode && python -m pytest tests/test_logger.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add utils/logger.py tests/test_logger.py
git commit -m "feat: add rotating file logger"
```

---

### Task 3: Utils — Exceptions & DB Engine

**Files:**
- Create: `utils/exceptions.py`
- Create: `utils/db_engine.py`
- Test: `tests/test_db_engine.py`

- [ ] **Step 1: Create exceptions**

```python
# utils/exceptions.py

class AutoReportError(Exception):
    """Base exception for auto-report-agent."""
    pass


class ConfigError(AutoReportError):
    """Configuration loading or parsing error."""
    pass


class DataFetchError(AutoReportError):
    """Database query execution error."""
    pass


class DataCleanError(AutoReportError):
    """Data cleaning error."""
    pass


class ReportGenerateError(AutoReportError):
    """Report generation error."""
    pass


class PushError(AutoReportError):
    """Report push/delivery error."""
    pass
```

- [ ] **Step 2: Write failing test for db_engine**

```python
# tests/test_db_engine.py
from utils.db_engine import get_engine


def test_get_engine_sqlite():
    engine = get_engine("test_sqlite", "sqlite:///test.db")
    assert engine is not None
    assert str(engine.url).startswith("sqlite")


def test_get_engine_caches():
    e1 = get_engine("cache_test", "sqlite:///test.db")
    e2 = get_engine("cache_test", "sqlite:///test.db")
    assert e1 is e2
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd D:/claudecode && python -m pytest tests/test_db_engine.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'utils.db_engine'`

- [ ] **Step 4: Implement db_engine**

```python
# utils/db_engine.py
from sqlalchemy import create_engine, Engine

_engines: dict[str, Engine] = {}


def get_engine(name: str, url: str, **kwargs) -> Engine:
    if name not in _engines:
        connect_args = {}
        if url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        _engines[name] = create_engine(url, connect_args=connect_args, **kwargs)
    return _engines[name]


def load_engines_from_config(databases_config: dict) -> dict[str, Engine]:
    engines = {}
    for name, cfg in databases_config.get("connections", {}).items():
        engines[name] = get_engine(name, cfg["url"])
    return engines


def clear_engines():
    _engines.clear()
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd D:/claudecode && python -m pytest tests/test_db_engine.py -v`
Expected: PASS (2 tests)

- [ ] **Step 6: Commit**

```bash
git add utils/exceptions.py utils/db_engine.py tests/test_db_engine.py
git commit -m "feat: add exceptions and SQLAlchemy engine factory"
```

---

### Task 4: Config Loader

**Files:**
- Create: `utils/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_config.py
import os
import tempfile
import yaml
from utils.config import load_yaml, load_report_config, get_template_vars


def test_load_yaml():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({"key": "value"}, f)
        f.flush()
        result = load_yaml(f.name)
        assert result == {"key": "value"}
    os.unlink(f.name)


def test_load_report_config():
    cfg = {
        "report_name": "Test",
        "data_sources": [
            {"name": "ds1", "database": "db1", "sql_template": "SELECT 1", "params": {}}
        ],
    }
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(cfg, f)
        f.flush()
        result = load_report_config(f.name)
        assert result["report_name"] == "Test"
        assert len(result["data_sources"]) == 1
    os.unlink(f.name)


def test_get_template_vars():
    vars = get_template_vars()
    assert "today" in vars
    assert "yesterday" in vars
    assert "start_date" in vars
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/claudecode && python -m pytest tests/test_config.py -v`
Expected: FAIL

- [ ] **Step 3: Implement config loader**

```python
# utils/config.py
import os
import yaml
from datetime import datetime, timedelta
from utils.exceptions import ConfigError


def load_yaml(path: str) -> dict:
    if not os.path.exists(path):
        raise ConfigError(f"Config file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_report_config(path: str) -> dict:
    cfg = load_yaml(path)
    required = ["report_name", "data_sources"]
    for key in required:
        if key not in cfg:
            raise ConfigError(f"Report config missing required key: {key}")
    cfg.setdefault("cleaning_rules", {})
    cfg.setdefault("kpis", [])
    cfg.setdefault("charts", [])
    cfg.setdefault("push", {})
    cfg.setdefault("schedule", None)
    return cfg


def get_template_vars() -> dict:
    today = datetime.now()
    yesterday = today - timedelta(days=1)
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    return {
        "today": today.strftime("%Y-%m-%d"),
        "yesterday": yesterday.strftime("%Y-%m-%d"),
        "start_date": yesterday.strftime("%Y-%m-%d"),
        "end_date": today.strftime("%Y-%m-%d"),
        "week_start": week_start.strftime("%Y-%m-%d"),
        "month_start": month_start.strftime("%Y-%m-%d"),
    }


def render_sql_template(template: str, params: dict) -> str:
    from jinja2 import Template
    return Template(template).render(**params)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/claudecode && python -m pytest tests/test_config.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add utils/config.py tests/test_config.py
git commit -m "feat: add YAML config loader with template variable support"
```

---

### Task 5: PipelineContext & BaseAgent

**Files:**
- Create: `agents/base.py`
- Test: `tests/test_base_agent.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_base_agent.py
from agents.base import BaseAgent, PipelineContext


class DummyAgent(BaseAgent):
    def execute(self, context: PipelineContext) -> PipelineContext:
        context["data"]["test"] = "hello"
        return context


def test_pipeline_context_init():
    ctx = PipelineContext(report_config={"report_name": "test"})
    assert ctx["report_config"]["report_name"] == "test"
    assert ctx["data"] == {}


def test_pipeline_context_setdefault():
    ctx = PipelineContext(report_config={})
    ctx.setdefault("data", {})
    assert isinstance(ctx["data"], dict)


def test_base_agent_execute():
    agent = DummyAgent("test_agent")
    ctx = PipelineContext(report_config={})
    result = agent.run(ctx)
    assert result["data"]["test"] == "hello"


def test_base_agent_logs():
    agent = DummyAgent("test_log")
    assert agent.logger is not None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/claudecode && python -m pytest tests/test_base_agent.py -v`
Expected: FAIL

- [ ] **Step 3: Implement BaseAgent and PipelineContext**

```python
# agents/base.py
import time
import logging
from abc import ABC, abstractmethod
from utils.logger import setup_logger


class PipelineContext(dict):
    """Shared context passed through the agent pipeline."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.setdefault("data", {})
        self.setdefault("params", {})
        self.setdefault("kpis", {})
        self.setdefault("push_result", {})
        self.setdefault("report_path", None)
        self.setdefault("report_config", {})


class BaseAgent(ABC):
    """Abstract base class for all pipeline agents."""

    def __init__(self, name: str):
        self.name = name
        self.logger = setup_logger(f"agent.{name}")

    @abstractmethod
    def execute(self, context: PipelineContext) -> PipelineContext:
        """Execute the agent logic. Must be implemented by subclasses."""
        ...

    def run(self, context: PipelineContext) -> PipelineContext:
        """Run with timing and logging."""
        self.logger.info(f"[{self.name}] Started")
        start = time.time()
        try:
            result = self.execute(context)
            elapsed = time.time() - start
            self.logger.info(f"[{self.name}] Completed in {elapsed:.2f}s")
            return result
        except Exception as e:
            elapsed = time.time() - start
            self.logger.error(f"[{self.name}] Failed after {elapsed:.2f}s: {e}", exc_info=True)
            raise
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/claudecode && python -m pytest tests/test_base_agent.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add agents/base.py tests/test_base_agent.py
git commit -m "feat: add PipelineContext and BaseAgent abstract base class"
```

---

### Task 6: DataFetcher Agent

**Files:**
- Create: `agents/data_fetcher.py`
- Test: `tests/test_data_fetcher.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_data_fetcher.py
import os
import tempfile
import sqlite3
import pandas as pd
from agents.data_fetcher import DataFetcher
from agents.base import PipelineContext


def _create_test_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE orders (id INTEGER, amount REAL, order_date TEXT)")
    conn.execute("INSERT INTO orders VALUES (1, 100.0, '2026-05-06')")
    conn.execute("INSERT INTO orders VALUES (2, 200.0, '2026-05-07')")
    conn.commit()
    conn.close()
    return path


def test_data_fetcher_executes_sql():
    db_path = _create_test_db()
    try:
        config = {
            "connections": {
                "test_db": {"type": "sqlite", "url": f"sqlite:///{db_path}"}
            }
        }
        ctx = PipelineContext(
            report_config={
                "data_sources": [
                    {
                        "name": "orders",
                        "database": "test_db",
                        "sql_template": "SELECT * FROM orders WHERE order_date >= '{{ yesterday }}'",
                        "params": {"yesterday": "2026-05-06"},
                    }
                ]
            },
            params={"yesterday": "2026-05-06", "today": "2026-05-07"},
        )
        agent = DataFetcher("fetcher", databases_config=config)
        result = agent.run(ctx)
        assert "orders" in result["data"]
        assert isinstance(result["data"]["orders"], pd.DataFrame)
        assert len(result["data"]["orders"]) == 2
    finally:
        os.unlink(db_path)


def test_data_fetcher_missing_source():
    config = {"connections": {"test_db": {"type": "sqlite", "url": "sqlite:///nonexistent.db"}}}
    ctx = PipelineContext(
        report_config={"data_sources": []},
        params={},
    )
    agent = DataFetcher("fetcher", databases_config=config)
    result = agent.run(ctx)
    assert result["data"] == {}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/claudecode && python -m pytest tests/test_data_fetcher.py -v`
Expected: FAIL

- [ ] **Step 3: Implement DataFetcher**

```python
# agents/data_fetcher.py
import pandas as pd
from jinja2 import Template
from agents.base import BaseAgent, PipelineContext
from utils.db_engine import get_engine
from utils.exceptions import DataFetchError


class DataFetcher(BaseAgent):
    def __init__(self, name: str, databases_config: dict):
        super().__init__(name)
        self.databases_config = databases_config

    def execute(self, context: PipelineContext) -> PipelineContext:
        data_sources = context["report_config"].get("data_sources", [])
        template_vars = context.get("params", {})

        for source in data_sources:
            source_name = source["name"]
            db_name = source["database"]
            sql_template = source["sql_template"]
            extra_params = source.get("params", {})

            merged_params = {**template_vars, **extra_params}
            rendered_sql = Template(sql_template).render(**merged_params)

            self.logger.info(f"Fetching [{source_name}] from [{db_name}]")
            self.logger.debug(f"SQL: {rendered_sql.strip()}")

            try:
                db_cfg = self.databases_config["connections"][db_name]
                engine = get_engine(db_name, db_cfg["url"])
                df = pd.read_sql(rendered_sql, engine)
                context["data"][source_name] = df
                self.logger.info(f"Fetched {len(df)} rows for [{source_name}]")
            except Exception as e:
                raise DataFetchError(f"Failed to fetch [{source_name}]: {e}") from e

        return context
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/claudecode && python -m pytest tests/test_data_fetcher.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add agents/data_fetcher.py tests/test_data_fetcher.py
git commit -m "feat: add DataFetcher agent with SQLAlchemy + Jinja2 SQL templates"
```

---

### Task 7: DataCleaner Agent

**Files:**
- Create: `agents/data_cleaner.py`
- Test: `tests/test_data_cleaner.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_data_cleaner.py
import pandas as pd
from agents.data_cleaner import DataCleaner
from agents.base import PipelineContext


def test_fillna():
    df = pd.DataFrame({"amount": [1.0, None, 3.0]})
    ctx = PipelineContext(
        report_config={
            "cleaning_rules": {
                "test_data": [
                    {"column": "amount", "action": "fillna", "value": 0}
                ]
            }
        },
        data={"test_data": df},
    )
    agent = DataCleaner("cleaner")
    result = agent.run(ctx)
    assert result["data"]["test_data"]["amount"].isna().sum() == 0


def test_cast_type():
    df = pd.DataFrame({"count": [1.0, 2.0, 3.0]})
    ctx = PipelineContext(
        report_config={
            "cleaning_rules": {
                "counts": [
                    {"column": "count", "action": "cast_type", "dtype": "int"}
                ]
            }
        },
        data={"counts": df},
    )
    agent = DataCleaner("cleaner")
    result = agent.run(ctx)
    assert result["data"]["counts"]["count"].dtype == int


def test_no_rules():
    df = pd.DataFrame({"x": [1, 2, 3]})
    ctx = PipelineContext(
        report_config={"cleaning_rules": {}},
        data={"raw": df},
    )
    agent = DataCleaner("cleaner")
    result = agent.run(ctx)
    assert len(result["data"]["raw"]) == 3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/claudecode && python -m pytest tests/test_data_cleaner.py -v`
Expected: FAIL

- [ ] **Step 3: Implement DataCleaner**

```python
# agents/data_cleaner.py
import pandas as pd
import numpy as np
from agents.base import BaseAgent, PipelineContext
from utils.exceptions import DataCleanError


class DataCleaner(BaseAgent):
    def execute(self, context: PipelineContext) -> PipelineContext:
        rules = context["report_config"].get("cleaning_rules", {})

        for source_name, source_rules in rules.items():
            if source_name not in context["data"]:
                self.logger.warning(f"Source [{source_name}] not in data, skipping cleaning")
                continue

            df = context["data"][source_name]
            self.logger.info(f"Cleaning [{source_name}]: {len(source_rules)} rules, {len(df)} rows")

            for rule in source_rules:
                df = self._apply_rule(df, rule, source_name)

            context["data"][source_name] = df

        return context

    def _apply_rule(self, df: pd.DataFrame, rule: dict, source_name: str) -> pd.DataFrame:
        action = rule["action"]
        column = rule.get("column")

        if column and column not in df.columns:
            self.logger.warning(f"[{source_name}] Column '{column}' not found, skipping rule")
            return df

        try:
            if action == "fillna":
                df[column] = df[column].fillna(rule["value"])
            elif action == "cast_type":
                dtype = rule["dtype"]
                if dtype == "int":
                    df[column] = df[column].fillna(0).astype(int)
                elif dtype == "float":
                    df[column] = df[column].astype(float)
                elif dtype == "str":
                    df[column] = df[column].astype(str)
            elif action == "clip_outliers":
                factor = rule.get("factor", 1.5)
                q1 = df[column].quantile(0.25)
                q3 = df[column].quantile(0.75)
                iqr = q3 - q1
                lower = q1 - factor * iqr
                upper = q3 + factor * iqr
                df[column] = df[column].clip(lower, upper)
            elif action == "drop_duplicates":
                subset = rule.get("columns")
                df = df.drop_duplicates(subset=subset)
            elif action == "rename_columns":
                mapping = rule["mapping"]
                df = df.rename(columns=mapping)
            else:
                self.logger.warning(f"Unknown cleaning action: {action}")
        except Exception as e:
            raise DataCleanError(f"Failed to apply rule {action} on {column}: {e}") from e

        return df
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/claudecode && python -m pytest tests/test_data_cleaner.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add agents/data_cleaner.py tests/test_data_cleaner.py
git commit -m "feat: add DataCleaner agent with declarative cleaning rules"
```

---

### Task 8: ReportGenerator Agent

**Files:**
- Create: `agents/report_generator.py`
- Create: `templates/report.html.j2`
- Test: `tests/test_report_generator.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_report_generator.py
import os
import tempfile
import pandas as pd
from agents.report_generator import ReportGenerator
from agents.base import PipelineContext


def _make_ctx(kpis=None, charts=None):
    df = pd.DataFrame({
        "dt": ["2026-05-06", "2026-05-07"],
        "order_count": [10, 15],
        "total_amount": [1000.0, 1500.0],
    })
    top = pd.DataFrame({
        "product_name": ["A", "B"],
        "revenue": [500.0, 300.0],
        "order_count": [5, 3],
    })
    return PipelineContext(
        report_config={
            "report_name": "Test Report",
            "kpis": kpis or [
                {"name": "Orders", "source": "sales", "column": "order_count", "aggregation": "sum"},
                {"name": "GMV", "source": "sales", "column": "total_amount", "aggregation": "sum", "format": "¥{:,.2f}"},
            ],
            "charts": charts or [
                {"type": "line", "title": "Trend", "source": "sales", "x": "dt", "y": "total_amount"},
                {"type": "bar", "title": "Top", "source": "top_products", "x": "product_name", "y": "revenue"},
            ],
        },
        data={"sales": df, "top_products": top},
        params={"today": "2026-05-07", "yesterday": "2026-05-06"},
    )


def test_report_generator_creates_html():
    with tempfile.TemporaryDirectory() as tmpdir:
        ctx = _make_ctx()
        agent = ReportGenerator("reporter", template_dir="templates", output_dir=tmpdir)
        result = agent.run(ctx)
        assert result["report_path"] is not None
        assert os.path.exists(result["report_path"])
        with open(result["report_path"], "r", encoding="utf-8") as f:
            content = f.read()
        assert "Test Report" in content
        assert "25" in content  # sum of order_count


def test_report_generator_computes_kpis():
    with tempfile.TemporaryDirectory() as tmpdir:
        ctx = _make_ctx()
        agent = ReportGenerator("reporter", template_dir="templates", output_dir=tmpdir)
        result = agent.run(ctx)
        kpis = result["kpis"]
        assert kpis["Orders"] == 25
        assert kpis["GMV"] == 2500.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/claudecode && python -m pytest tests/test_report_generator.py -v`
Expected: FAIL

- [ ] **Step 3: Create Jinja2 HTML template**

```html
<!-- templates/report.html.j2 -->
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ report_name }} - {{ date }}</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #f5f7fa; color: #333; }
        .container { max-width: 1200px; margin: 0 auto; padding: 24px; }
        .header { text-align: center; margin-bottom: 32px; }
        .header h1 { font-size: 28px; color: #1a1a2e; }
        .header .date { color: #666; margin-top: 8px; }
        .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 32px; }
        .kpi-card { background: white; border-radius: 12px; padding: 24px; text-align: center; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
        .kpi-card .label { font-size: 14px; color: #888; margin-bottom: 8px; }
        .kpi-card .value { font-size: 32px; font-weight: 700; color: #1a1a2e; }
        .kpi-card .change { font-size: 14px; margin-top: 8px; }
        .kpi-card .change.up { color: #52c41a; }
        .kpi-card .change.down { color: #f5222d; }
        .charts-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(500px, 1fr)); gap: 24px; }
        .chart-box { background: white; border-radius: 12px; padding: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
        .chart-box h3 { margin-bottom: 16px; color: #1a1a2e; }
        .chart-container { width: 100%; height: 400px; }
    </style>
</head>
<body>
<div class="container">
    <div class="header">
        <h1>{{ report_name }}</h1>
        <div class="date">{{ date }}</div>
    </div>
    <div class="kpi-grid">
        {% for kpi in kpi_list %}
        <div class="kpi-card">
            <div class="label">{{ kpi.name }}</div>
            <div class="value">{{ kpi.display_value }}</div>
            {% if kpi.change is not none %}
            <div class="change {{ 'up' if kpi.change >= 0 else 'down' }}">
                {{ '↑' if kpi.change >= 0 else '↓' }} {{ kpi.change_str }}
            </div>
            {% endif %}
        </div>
        {% endfor %}
    </div>
    <div class="charts-grid">
        {% for chart in charts_html %}
        <div class="chart-box">
            <h3>{{ chart.title }}</h3>
            <div class="chart-container" id="{{ chart.id }}">{{ chart.html | safe }}</div>
        </div>
        {% endfor %}
    </div>
</div>
</body>
</html>
```

- [ ] **Step 4: Implement ReportGenerator**

```python
# agents/report_generator.py
import os
import datetime
from jinja2 import Environment, FileSystemLoader
import pyecharts.options as opts
from pyecharts.charts import Line, Bar, Pie
from pyecharts.commons.utils import JsCode
from agents.base import BaseAgent, PipelineContext
from utils.exceptions import ReportGenerateError


class ReportGenerator(BaseAgent):
    def __init__(self, name: str, template_dir: str = "templates", output_dir: str = "output"):
        super().__init__(name)
        self.template_dir = template_dir
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def execute(self, context: PipelineContext) -> PipelineContext:
        report_config = context["report_config"]
        report_name = report_config["report_name"]
        date_str = context["params"].get("today", datetime.date.today().strftime("%Y-%m-%d"))

        kpi_list = self._compute_kpis(report_config.get("kpis", []), context)
        context["kpis"] = {k["name"]: k["value"] for k in kpi_list}

        charts_html = self._render_charts(report_config.get("charts", []), context)

        env = Environment(loader=FileSystemLoader(self.template_dir))
        template = env.get_template("report.html.j2")
        html = template.render(
            report_name=report_name,
            date=date_str,
            kpi_list=kpi_list,
            charts_html=charts_html,
        )

        filename = f"{report_name.replace(' ', '_')}_{date_str}.html"
        report_path = os.path.join(self.output_dir, filename)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(html)

        context["report_path"] = report_path
        self.logger.info(f"Report saved to {report_path}")
        return context

    def _compute_kpis(self, kpi_configs: list, context: PipelineContext) -> list:
        kpi_list = []
        for cfg in kpi_configs:
            source = cfg["source"]
            column = cfg["column"]
            agg = cfg.get("aggregation", "sum")
            fmt = cfg.get("format")
            compare = cfg.get("compare")

            if source not in context["data"]:
                self.logger.warning(f"KPI source [{source}] not found in data")
                continue

            df = context["data"][source]
            if column not in df.columns:
                self.logger.warning(f"KPI column [{column}] not found in [{source}]")
                continue

            agg_func = getattr(df[column], agg, df[column].sum)
            value = agg_func()

            if fmt:
                display_value = fmt.format(value)
            else:
                display_value = str(round(value, 2))

            change = None
            change_str = ""
            if compare == "yesterday" and len(df) >= 2:
                sorted_df = df.sort_values(df.columns[0])
                values = sorted_df[column].tolist()
                if len(values) >= 2 and values[-2] != 0:
                    change = ((values[-1] - values[-2]) / values[-2]) * 100
                    change_str = f"{change:+.1f}%"

            kpi_list.append({
                "name": cfg["name"],
                "value": value,
                "display_value": display_value,
                "change": change,
                "change_str": change_str,
            })
        return kpi_list

    def _render_charts(self, chart_configs: list, context: PipelineContext) -> list:
        charts_html = []
        for i, cfg in enumerate(chart_configs):
            chart_type = cfg["type"]
            source = cfg["source"]
            title = cfg.get("title", f"Chart {i}")

            if source not in context["data"]:
                self.logger.warning(f"Chart source [{source}] not found")
                continue

            df = context["data"][source]

            try:
                if chart_type == "line":
                    chart = self._make_line(df, cfg)
                elif chart_type == "bar":
                    chart = self._make_bar(df, cfg)
                elif chart_type == "pie":
                    chart = self._make_pie(df, cfg)
                else:
                    self.logger.warning(f"Unknown chart type: {chart_type}")
                    continue

                chart_html = chart.render_embed()
                charts_html.append({"id": f"chart_{i}", "title": title, "html": chart_html})
            except Exception as e:
                raise ReportGenerateError(f"Failed to render chart [{title}]: {e}") from e

        return charts_html

    def _make_line(self, df, cfg):
        days = cfg.get("days")
        if days:
            df = df.tail(days)
        x_col, y_col = cfg["x"], cfg["y"]
        c = Line()
        c.add_xaxis(df[x_col].astype(str).tolist())
        c.add_yaxis(y_col, df[y_col].round(2).tolist(), is_smooth=True)
        c.set_global_opts(
            title_opts=opts.TitleOpts(title=cfg.get("title")),
            tooltip_opts=opts.TooltipOpts(trigger="axis"),
        )
        return c

    def _make_bar(self, df, cfg):
        x_col, y_col = cfg["x"], cfg["y"]
        c = Bar()
        c.add_xaxis(df[x_col].astype(str).tolist())
        c.add_yaxis(y_col, df[y_col].round(2).tolist())
        c.set_global_opts(
            title_opts=opts.TitleOpts(title=cfg.get("title")),
            xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=30)),
        )
        return c

    def _make_pie(self, df, cfg):
        name_col, value_col = cfg["name_col"], cfg["value_col"]
        data_pair = [list(z) for z in zip(df[name_col].astype(str), df[value_col])]
        c = Pie()
        c.add("", data_pair)
        c.set_global_opts(title_opts=opts.TitleOpts(title=cfg.get("title")))
        c.set_series_opts(label_opts=opts.LabelOpts(formatter="{b}: {d}%"))
        return c
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd D:/claudecode && python -m pytest tests/test_report_generator.py -v`
Expected: PASS (2 tests)

- [ ] **Step 6: Commit**

```bash
git add agents/report_generator.py templates/report.html.j2 tests/test_report_generator.py
git commit -m "feat: add ReportGenerator with PyEcharts charts and Jinja2 HTML template"
```

---

### Task 9: PushSender Agent

**Files:**
- Create: `agents/push_sender.py`
- Test: `tests/test_push_sender.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_push_sender.py
from unittest.mock import patch, MagicMock
from agents.push_sender import PushSender
from agents.base import PipelineContext


def _make_ctx():
    return PipelineContext(
        report_config={
            "report_name": "Test Report",
            "push": {"channel": "wechat_work"},
        },
        params={"today": "2026-05-07"},
        kpis={"Orders": 25, "GMV": 2500.0},
        report_path="/tmp/test_report.html",
    )


@patch("agents.push_sender.requests.post")
def test_push_sender_sends_markdown(mock_post):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"errcode": 0}
    mock_post.return_value = mock_response

    channels_config = {
        "channels": {
            "wechat_work": {
                "type": "wechat_work",
                "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=test",
            }
        }
    }
    ctx = _make_ctx()
    agent = PushSender("pusher", channels_config=channels_config)
    result = agent.run(ctx)
    assert result["push_result"]["success"] is True
    mock_post.assert_called_once()


@patch("agents.push_sender.requests.post")
def test_push_sender_handles_failure(mock_post):
    mock_post.side_effect = Exception("Network error")
    channels_config = {
        "channels": {
            "wechat_work": {
                "type": "wechat_work",
                "webhook_url": "https://example.com/webhook",
            }
        }
    }
    ctx = _make_ctx()
    agent = PushSender("pusher", channels_config=channels_config)
    result = agent.run(ctx)
    assert result["push_result"]["success"] is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/claudecode && python -m pytest tests/test_push_sender.py -v`
Expected: FAIL

- [ ] **Step 3: Implement PushSender**

```python
# agents/push_sender.py
import json
import datetime
import requests
from agents.base import BaseAgent, PipelineContext
from utils.exceptions import PushError


class PushSender(BaseAgent):
    def __init__(self, name: str, channels_config: dict):
        super().__init__(name)
        self.channels_config = channels_config

    def execute(self, context: PipelineContext) -> PipelineContext:
        push_cfg = context["report_config"].get("push", {})
        channel_name = push_cfg.get("channel")

        if not channel_name:
            self.logger.warning("No push channel configured, skipping")
            context["push_result"] = {"success": False, "reason": "no channel"}
            return context

        channels = self.channels_config.get("channels", {})
        if channel_name not in channels:
            self.logger.error(f"Channel [{channel_name}] not found in push_channels.yaml")
            context["push_result"] = {"success": False, "reason": "channel not found"}
            return context

        channel = channels[channel_name]

        try:
            if channel["type"] == "wechat_work":
                self._send_wechat_work(channel, context)
            else:
                self.logger.warning(f"Unsupported channel type: {channel['type']}")
                context["push_result"] = {"success": False, "reason": "unsupported type"}
                return context
            context["push_result"] = {"success": True}
        except Exception as e:
            self.logger.error(f"Push failed: {e}", exc_info=True)
            context["push_result"] = {"success": False, "reason": str(e)}

        return context

    def _send_wechat_work(self, channel: dict, context: PipelineContext):
        webhook_url = channel["webhook_url"]
        report_name = context["report_config"]["report_name"]
        date_str = context["params"].get("today", datetime.date.today().strftime("%Y-%m-%d"))
        kpis = context.get("kpis", {})
        report_path = context.get("report_path", "")

        kpi_lines = []
        for name, value in kpis.items():
            if isinstance(value, float):
                kpi_lines.append(f"> **{name}**: ¥{value:,.2f}")
            else:
                kpi_lines.append(f"> **{name}**: {value}")

        md_content = f"""# {report_name}
> {date_str}

{chr(10).join(kpi_lines)}

[View Full Report]({report_path})
"""
        payload = {
            "msgtype": "markdown",
            "markdown": {"content": md_content},
        }

        self.logger.info(f"Sending to WeChat Work webhook")
        resp = requests.post(webhook_url, json=payload, timeout=10)
        resp.raise_for_status()
        result = resp.json()
        if result.get("errcode", 0) != 0:
            raise PushError(f"WeChat Work API error: {result}")
        self.logger.info("WeChat Work push succeeded")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/claudecode && python -m pytest tests/test_push_sender.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add agents/push_sender.py tests/test_push_sender.py
git commit -m "feat: add PushSender agent with WeChat Work webhook support"
```

---

### Task 10: Orchestrator

**Files:**
- Create: `orchestrator.py`
- Test: `tests/test_pipeline.py`

- [ ] **Step 1: Write failing test**

```python
# tests/test_pipeline.py
import os
import tempfile
import sqlite3
from orchestrator import PipelineOrchestrator


def _create_test_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE orders (id INTEGER, amount REAL, order_date TEXT, product_name TEXT)")
    conn.execute("INSERT INTO orders VALUES (1, 100.0, '2026-05-06', 'Product A')")
    conn.execute("INSERT INTO orders VALUES (2, 200.0, '2026-05-07', 'Product B')")
    conn.commit()
    conn.close()
    return path


def test_orchestrator_runs_pipeline():
    db_path = _create_test_db()
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_url = f"sqlite:///{db_path}"
            report_config = {
                "report_name": "Test",
                "data_sources": [
                    {
                        "name": "sales",
                        "database": "test_db",
                        "sql_template": "SELECT DATE(order_date) as dt, COUNT(*) as order_count, SUM(amount) as total_amount FROM orders GROUP BY DATE(order_date)",
                        "params": {},
                    }
                ],
                "cleaning_rules": {},
                "kpis": [
                    {"name": "Orders", "source": "sales", "column": "order_count", "aggregation": "sum"}
                ],
                "charts": [],
                "push": {},
            }
            databases_config = {"connections": {"test_db": {"type": "sqlite", "url": db_url}}}
            channels_config = {"channels": {}}

            orch = PipelineOrchestrator(
                report_config=report_config,
                databases_config=databases_config,
                channels_config=channels_config,
                template_dir="templates",
                output_dir=tmpdir,
            )
            result = orch.run()
            assert result["report_path"] is not None
            assert os.path.exists(result["report_path"])
    finally:
        os.unlink(db_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/claudecode && python -m pytest tests/test_pipeline.py -v`
Expected: FAIL

- [ ] **Step 3: Implement Orchestrator**

```python
# orchestrator.py
import time
from utils.config import get_template_vars, load_yaml
from utils.logger import setup_logger
from agents.base import PipelineContext
from agents.data_fetcher import DataFetcher
from agents.data_cleaner import DataCleaner
from agents.report_generator import ReportGenerator
from agents.push_sender import PushSender


class PipelineOrchestrator:
    def __init__(
        self,
        report_config: dict,
        databases_config: dict,
        channels_config: dict,
        template_dir: str = "templates",
        output_dir: str = "output",
    ):
        self.report_config = report_config
        self.logger = setup_logger("orchestrator")
        self.agents = [
            DataFetcher("data_fetcher", databases_config=databases_config),
            DataCleaner("data_cleaner"),
            ReportGenerator("report_generator", template_dir=template_dir, output_dir=output_dir),
            PushSender("push_sender", channels_config=channels_config),
        ]

    def run(self) -> PipelineContext:
        report_name = self.report_config["report_name"]
        self.logger.info(f"=== Pipeline started: {report_name} ===")
        start = time.time()

        context = PipelineContext(
            report_config=self.report_config,
            params=get_template_vars(),
        )

        for agent in self.agents:
            context = agent.run(context)

        elapsed = time.time() - start
        self.logger.info(f"=== Pipeline completed: {report_name} in {elapsed:.2f}s ===")
        return context


def run_report(
    report_config_path: str,
    databases_config_path: str = "config/databases.yaml",
    channels_config_path: str = "config/push_channels.yaml",
    template_dir: str = "templates",
    output_dir: str = "output",
) -> PipelineContext:
    report_config = load_yaml(report_config_path)
    databases_config = load_yaml(databases_config_path)
    channels_config = load_yaml(channels_config_path)

    orch = PipelineOrchestrator(
        report_config=report_config,
        databases_config=databases_config,
        channels_config=channels_config,
        template_dir=template_dir,
        output_dir=output_dir,
    )
    return orch.run()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/claudecode && python -m pytest tests/test_pipeline.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add orchestrator.py tests/test_pipeline.py
git commit -m "feat: add PipelineOrchestrator chaining all 4 agents"
```

---

### Task 11: Scheduler

**Files:**
- Create: `scheduler/scheduler.py`

- [ ] **Step 1: Implement scheduler**

```python
# scheduler/scheduler.py
import os
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from utils.config import load_yaml
from utils.logger import setup_logger
from orchestrator import PipelineOrchestrator


logger = setup_logger("scheduler")


def run_report_job(report_config_path: str, databases_config: dict, channels_config: dict, template_dir: str, output_dir: str):
    from utils.config import load_yaml as _load
    report_config = _load(report_config_path)
    orch = PipelineOrchestrator(
        report_config=report_config,
        databases_config=databases_config,
        channels_config=channels_config,
        template_dir=template_dir,
        output_dir=output_dir,
    )
    orch.run()


def start_scheduler(
    reports_dir: str = "config/reports",
    databases_config_path: str = "config/databases.yaml",
    channels_config_path: str = "config/push_channels.yaml",
    template_dir: str = "templates",
    output_dir: str = "output",
):
    databases_config = load_yaml(databases_config_path)
    channels_config = load_yaml(channels_config_path)

    scheduler = BlockingScheduler(timezone="Asia/Shanghai")

    for filename in os.listdir(reports_dir):
        if not filename.endswith(".yaml"):
            continue
        filepath = os.path.join(reports_dir, filename)
        report_config = load_yaml(filepath)
        cron_expr = report_config.get("schedule")
        if not cron_expr:
            logger.warning(f"No schedule in {filename}, skipping")
            continue

        parts = cron_expr.split()
        trigger = CronTrigger(
            minute=parts[0], hour=parts[1], day=parts[2], month=parts[3], day_of_week=parts[4]
        )

        scheduler.add_job(
            run_report_job,
            trigger=trigger,
            args=[filepath, databases_config, channels_config, template_dir, output_dir],
            id=f"report_{filename}",
            name=report_config.get("report_name", filename),
        )
        logger.info(f"Scheduled [{report_config.get('report_name')}] with cron: {cron_expr}")

    logger.info("Scheduler started, waiting for jobs...")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped")
```

- [ ] **Step 2: Commit**

```bash
git add scheduler/scheduler.py
git commit -m "feat: add APScheduler wrapper for cron-based report scheduling"
```

---

### Task 12: Demo Data & main.py

**Files:**
- Create: `demo/init_demo_db.py`
- Create: `main.py`

- [ ] **Step 1: Create demo database initializer**

```python
# demo/init_demo_db.py
import os
import sqlite3
import random
from datetime import datetime, timedelta


def init_demo_db(db_path: str = "demo/demo.db"):
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    if os.path.exists(db_path):
        os.remove(db_path)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            order_date TEXT NOT NULL,
            product_name TEXT NOT NULL,
            region TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            amount REAL NOT NULL
        )
    """)

    products = ["Laptop", "Phone", "Tablet", "Headphones", "Keyboard", "Mouse", "Monitor", "Speaker", "Camera", "Watch"]
    regions = ["North", "South", "East", "West", "Central"]
    today = datetime.now().date()

    row_id = 1
    for day_offset in range(30, -1, -1):
        date = today - timedelta(days=day_offset)
        num_orders = random.randint(20, 50)
        for _ in range(num_orders):
            product = random.choice(products)
            region = random.choice(regions)
            quantity = random.randint(1, 10)
            base_price = {"Laptop": 5000, "Phone": 3000, "Tablet": 2000, "Headphones": 300,
                         "Keyboard": 200, "Mouse": 100, "Monitor": 1500, "Speaker": 500,
                         "Camera": 3000, "Watch": 1500}
            amount = round(base_price[product] * quantity * random.uniform(0.8, 1.2), 2)
            cur.execute(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)",
                (row_id, date.strftime("%Y-%m-%d"), product, region, quantity, amount),
            )
            row_id += 1

    conn.commit()
    total = cur.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    conn.close()
    print(f"Demo database created at {db_path} with {total} rows")


if __name__ == "__main__":
    init_demo_db()
```

- [ ] **Step 2: Create main.py**

```python
# main.py
import argparse
import os
import sys
import webbrowser

from utils.config import load_yaml
from utils.logger import setup_logger
from orchestrator import PipelineOrchestrator, run_report


def main():
    parser = argparse.ArgumentParser(description="Auto Report Agent")
    parser.add_argument("--report", type=str, help="Report config filename (e.g. daily_sales)")
    parser.add_argument("--demo", action="store_true", help="Run with demo SQLite data")
    parser.add_argument("--serve", action="store_true", help="Start scheduler service")
    parser.add_argument("--open", action="store_true", help="Open report in browser after generation")
    args = parser.parse_args()

    logger = setup_logger("main")

    if args.demo:
        from demo.init_demo_db import init_demo_db
        init_demo_db()

    if args.serve:
        from scheduler.scheduler import start_scheduler
        logger.info("Starting scheduler service...")
        start_scheduler()
        return

    if not args.report:
        parser.error("--report is required (or use --serve for scheduler mode)")

    report_path = f"config/reports/{args.report}.yaml"
    if not os.path.exists(report_path):
        logger.error(f"Report config not found: {report_path}")
        sys.exit(1)

    logger.info(f"Running report: {args.report}")
    context = run_report(report_path)

    if context.get("report_path") and args.open:
        webbrowser.open(f"file://{os.path.abspath(context['report_path'])}")

    push_result = context.get("push_result", {})
    if push_result.get("success"):
        logger.info("Report pushed successfully")
    elif push_result.get("reason") == "no channel":
        logger.info("No push channel configured, report generated locally")
    else:
        logger.warning(f"Push result: {push_result}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Commit**

```bash
git add demo/init_demo_db.py main.py
git commit -m "feat: add demo data generator and CLI entry point"
```

---

### Task 13: README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Create README**

```markdown
# Auto Report Agent

Automated data report generation system. Fetches data from databases, cleans it, generates interactive HTML reports with charts, and pushes to WeChat Work.

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run Demo

```bash
python main.py --report daily_sales --demo --open
```

This creates a SQLite demo database with 30 days of mock sales data, generates an HTML report, and opens it in your browser.

### 3. Run with real database

Edit `config/databases.yaml` with your database connection:

```yaml
connections:
  main_db:
    type: postgresql
    url: "postgresql://user:pass@host:5432/dbname"
```

Edit `config/reports/daily_sales.yaml` with your SQL queries and KPI definitions.

Run:

```bash
python main.py --report daily_sales --open
```

### 4. Schedule automatic reports

```bash
python main.py --serve
```

This starts APScheduler and runs reports based on their `schedule` cron expressions.

## Project Structure

| Directory | Purpose |
|-----------|---------|
| `config/` | YAML configuration files |
| `agents/` | Pipeline agents (fetch, clean, generate, push) |
| `templates/` | Jinja2 HTML report templates |
| `scheduler/` | APScheduler wrapper |
| `utils/` | Logger, DB engine, config loader |
| `demo/` | Demo database initializer |
| `output/` | Generated HTML reports |
| `logs/` | Application logs |

## Adding a New Report

1. Create `config/reports/my_report.yaml` with data sources, cleaning rules, KPIs, and charts
2. Run: `python main.py --report my_report`

## Adding a New Push Channel

1. Implement `BasePushChannel` in `agents/push_sender.py`
2. Add channel config to `config/push_channels.yaml`
3. Reference in report YAML under `push.channel`
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add README with quick start guide"
```

---

### Task 14: End-to-End Verification

- [ ] **Step 1: Install dependencies**

Run: `cd D:/claudecode && pip install -r requirements.txt`

- [ ] **Step 2: Run all tests**

Run: `cd D:/claudecode && python -m pytest tests/ -v`
Expected: All tests pass

- [ ] **Step 3: Run demo end-to-end**

Run: `cd D:/claudecode && python main.py --report daily_sales --demo --open`
Expected:
- Demo DB created with ~1000 rows
- HTML report generated in `output/`
- Browser opens the report
- KPI cards show order count and GMV
- Charts render (line trend, bar ranking, pie composition)

- [ ] **Step 4: Verify logs**

Run: `cat D:/claudecode/logs/main.log`
Expected: INFO logs showing each agent starting and completing with timing

- [ ] **Step 5: Final commit**

```bash
git add -A
git commit -m "feat: complete auto-report-agent system with demo"
```
