# 自动化报表生成系统

基于 Agent 管道架构的自动化数据报表系统。从数据库拉取数据、清洗转换、生成交互式 HTML 报表（含 KPI 指标与图表），并推送到企业微信等渠道。

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 演示模式

使用内置模拟数据一键体验：

```bash
python main.py --report daily_sales --demo --open
```

生成的报表效果如下：

![销售日报演示](docs/images/report-full.png)

- `--demo` 自动创建 SQLite 演示数据库（30 天模拟销售数据）
- `--report daily_sales` 运行 `config/reports/daily_sales.yaml` 中定义的报表
- `--open` 生成后自动在浏览器中打开

### 连接真实数据库

1. 编辑 `config/databases.yaml`，添加数据库连接：

```yaml
connections:
  main_db:
    type: mysql
    url: "mysql+pymysql://用户名:密码@主机:3306/数据库名"
```

2. 在 `config/reports/` 下创建或编辑报表配置（参考 `daily_sales.yaml`）

3. 运行：

```bash
python main.py --report daily_sales --open
```

### 定时调度

启动调度服务，按配置中的 Cron 表达式自动执行报表：

```bash
python main.py --serve
```

系统会扫描 `config/reports/` 下所有 YAML 文件，解析 `schedule` 字段（5 位 Cron 表达式），自动定时运行。时区为 `Asia/Shanghai`。

## 项目结构

| 路径 | 说明 |
|------|------|
| `main.py` | 命令行入口（`--report`、`--demo`、`--serve`、`--open`） |
| `orchestrator.py` | 管道编排器，串联 4 个 Agent |
| `agents/base.py` | `BaseAgent` 抽象基类与 `PipelineContext` 上下文 |
| `agents/data_fetcher.py` | 数据接入 Agent：执行 SQL 查询 |
| `agents/data_cleaner.py` | 数据清洗 Agent：空值填充、类型转换、离群值裁剪等 |
| `agents/report_generator.py` | 报表生成 Agent：KPI 计算、PyEcharts 图表、HTML 渲染 |
| `agents/push_sender.py` | 推送 Agent：企业微信 Webhook 推送 |
| `scheduler/scheduler.py` | APScheduler 定时调度封装 |
| `demo/init_demo_db.py` | 演示数据生成脚本 |
| `utils/config.py` | YAML 配置加载与模板变量工具 |
| `utils/db_engine.py` | SQLAlchemy 引擎创建与缓存 |
| `utils/logger.py` | 滚动文件 + 控制台日志 |
| `utils/exceptions.py` | 自定义异常层级 |
| `config/databases.yaml` | 数据库连接配置 |
| `config/push_channels.yaml` | 推送渠道配置（企业微信 Webhook 地址） |
| `config/reports/*.yaml` | 报表配置（数据源、KPI、图表、调度时间） |
| `templates/report.html.j2` | Jinja2 HTML 报表模板 |
| `tests/` | 单元测试与集成测试 |

## 新增报表

在 `config/reports/` 下创建 YAML 文件，例如 `config/reports/weekly_inventory.yaml`：

```yaml
report_name: "库存周报"
schedule: "0 9 * * 1"   # 每周一上午 9 点

data_sources:
  - name: inventory_summary
    database: main_db
    sql_template: |
      SELECT product_name, SUM(quantity) as total_qty
      FROM inventory
      WHERE warehouse = '{{ region }}'
      GROUP BY product_name

cleaning_rules: {}

kpis:
  - name: "库存总量"
    source: inventory_summary
    column: total_qty
    aggregation: sum

charts:
  - type: bar
    title: "各商品库存量"
    source: inventory_summary
    x: product_name
    y: total_qty

push:
  channel: wechat_work
```

运行：`python main.py --report weekly_inventory`

## 新增推送渠道

1. 编辑 `config/push_channels.yaml`，添加渠道：

```yaml
channels:
  wechat_work:
    type: wechat_work
    webhook_url: "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=你的KEY"
  dingtalk:
    type: dingtalk
    webhook_url: "https://oapi.dingtalk.com/robot/send?access_token=你的TOKEN"
```

2. 在报表配置中引用渠道名：

```yaml
push:
  channel: dingtalk
```

3. 若渠道类型尚未支持，在 `agents/push_sender.py` 中添加对应的发送方法。

## 技术栈

| 组件 | 技术 |
|------|------|
| 数据库连接 | SQLAlchemy |
| 数据处理 | pandas |
| 可视化 | PyEcharts（交互式图表） |
| HTML 模板 | Jinja2 |
| 定时调度 | APScheduler |
| 配置管理 | PyYAML |
| 推送 | 企业微信 Webhook API |
