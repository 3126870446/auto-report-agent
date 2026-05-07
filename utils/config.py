"""Configuration loading utilities for the auto-report-agent system."""

import os
from datetime import date, timedelta
from typing import Any

import yaml
from jinja2 import Environment, BaseLoader

from utils.exceptions import ConfigError


def load_yaml(path: str) -> Any:
    """Load a YAML file and return its contents.

    Args:
        path: Path to the YAML file.

    Returns:
        Parsed YAML content.

    Raises:
        ConfigError: If the file does not exist or cannot be parsed.
    """
    if not os.path.exists(path):
        raise ConfigError(f"Config file not found: {path}")

    try:
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ConfigError(f"Failed to parse YAML file '{path}': {e}") from e


def load_report_config(path: str) -> dict:
    """Load and validate a report configuration file.

    The config must contain at minimum:
    - report_name: str
    - data_sources: list

    Args:
        path: Path to the report config YAML.

    Returns:
        Validated config dict.

    Raises:
        ConfigError: If file is missing, invalid, or lacks required fields.
    """
    config = load_yaml(path)

    if not isinstance(config, dict):
        raise ConfigError(f"Report config must be a dict, got {type(config).__name__}")

    missing = []
    if "report_name" not in config:
        missing.append("report_name")
    if "data_sources" not in config:
        missing.append("data_sources")

    if missing:
        raise ConfigError(
            f"Report config '{path}' is missing required fields: {', '.join(missing)}"
        )

    return config


def get_template_vars() -> dict[str, str]:
    """Return a dict of date-related template variables for SQL rendering.

    Returns:
        Dict with keys: today, yesterday, start_date, end_date, week_start, month_start.
    """
    today = date.today()
    yesterday = today - timedelta(days=1)

    # start_date / end_date default to yesterday (common for daily reports)
    start_date = yesterday
    end_date = yesterday

    # Monday of the current week
    week_start = today - timedelta(days=today.weekday())

    # First day of the current month
    month_start = today.replace(day=1)

    return {
        "today": today.strftime("%Y-%m-%d"),
        "yesterday": yesterday.strftime("%Y-%m-%d"),
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "week_start": week_start.strftime("%Y-%m-%d"),
        "month_start": month_start.strftime("%Y-%m-%d"),
    }


def render_sql_template(template: str, params: dict[str, Any] | None = None) -> str:
    """Render a Jinja2 SQL template with the given parameters.

    Args:
        template: Jinja2 template string.
        params: Variables to inject into the template.

    Returns:
        Rendered SQL string.
    """
    env = Environment(loader=BaseLoader(), autoescape=False)
    tmpl = env.from_string(template)
    return tmpl.render(params or {})
