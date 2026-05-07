"""Tests for utils.config module."""

import os
import shutil
import tempfile

import pytest

from utils.config import get_template_vars, load_report_config, load_yaml
from utils.exceptions import ConfigError


class TestLoadYaml:
    """Tests for load_yaml."""

    def setup_method(self):
        self.tmp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_load_yaml(self):
        """Should load a simple YAML file and return parsed content."""
        path = os.path.join(self.tmp_dir, "test.yaml")
        with open(path, "w", encoding="utf-8") as f:
            f.write("key: value\nlist:\n  - a\n  - b\n")

        result = load_yaml(path)
        assert result == {"key": "value", "list": ["a", "b"]}

    def test_load_yaml_missing_file(self):
        """Should raise ConfigError for a non-existent file."""
        with pytest.raises(ConfigError, match="not found"):
            load_yaml("/nonexistent/path.yaml")


class TestLoadReportConfig:
    """Tests for load_report_config."""

    def setup_method(self):
        self.tmp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_load_report_config(self):
        """Should load and validate a valid report config."""
        path = os.path.join(self.tmp_dir, "report.yaml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(
                "report_name: daily_sales\n"
                "data_sources:\n"
                "  - name: orders_db\n"
                "    query: SELECT * FROM orders\n"
            )

        result = load_report_config(path)
        assert result["report_name"] == "daily_sales"
        assert isinstance(result["data_sources"], list)
        assert len(result["data_sources"]) == 1

    def test_load_report_config_missing_fields(self):
        """Should raise ConfigError when required fields are missing."""
        path = os.path.join(self.tmp_dir, "bad.yaml")
        with open(path, "w", encoding="utf-8") as f:
            f.write("some_key: some_value\n")

        with pytest.raises(ConfigError, match="missing required fields"):
            load_report_config(path)


class TestGetTemplateVars:
    """Tests for get_template_vars."""

    def test_get_template_vars(self):
        """Should return all expected date variables."""
        result = get_template_vars()

        expected_keys = {"today", "yesterday", "start_date", "end_date", "week_start", "month_start"}
        assert set(result.keys()) == expected_keys

        # All values should be valid date strings
        for key, val in result.items():
            assert isinstance(val, str), f"{key} should be a string"
            # Should be parseable as a date
            from datetime import datetime
            datetime.strptime(val, "%Y-%m-%d")

        # yesterday should be one day before today
        from datetime import datetime, timedelta
        today = datetime.strptime(result["today"], "%Y-%m-%d").date()
        yesterday = datetime.strptime(result["yesterday"], "%Y-%m-%d").date()
        assert yesterday == today - timedelta(days=1)

        # week_start should be a Monday
        week_start = datetime.strptime(result["week_start"], "%Y-%m-%d").date()
        assert week_start.weekday() == 0  # Monday

        # month_start should be the 1st of the month
        month_start = datetime.strptime(result["month_start"], "%Y-%m-%d").date()
        assert month_start.day == 1
