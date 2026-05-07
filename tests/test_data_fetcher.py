"""Tests for agents.data_fetcher module."""

import os
import sqlite3
import tempfile

import pandas as pd
import pytest

from agents.base import PipelineContext
from agents.data_fetcher import DataFetcher
from utils.db_engine import clear_engines, get_engine
from utils.exceptions import DataFetchError


class TestDataFetcher:
    """Tests for the DataFetcher agent."""

    def setup_method(self):
        """Clear engine cache before each test."""
        clear_engines()

    def teardown_method(self):
        """Clear engine cache after each test."""
        clear_engines()

    def test_data_fetcher_executes_sql(self):
        """DataFetcher should execute SQL from a data_source and store the DataFrame."""
        # Create a temp SQLite DB with an orders table
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        db_path = tmp.name

        try:
            conn = sqlite3.connect(db_path)
            conn.execute(
                "CREATE TABLE orders (id INTEGER, amount REAL, order_date TEXT)"
            )
            conn.execute("INSERT INTO orders VALUES (1, 99.5, '2024-01-01')")
            conn.execute("INSERT INTO orders VALUES (2, 200.0, '2024-01-02')")
            conn.commit()
            conn.close()

            url = f"sqlite:///{db_path}"
            databases_config = {
                "main_db": {"url": url},
            }

            ctx = PipelineContext()
            ctx["report_config"] = {
                "data_sources": [
                    {
                        "name": "orders",
                        "db": "main_db",
                        "sql": "SELECT * FROM orders",
                    }
                ]
            }

            agent = DataFetcher(name="test_fetcher", databases_config=databases_config)
            result = agent.execute(ctx)

            assert "orders" in result["data"]
            df = result["data"]["orders"]
            assert isinstance(df, pd.DataFrame)
            assert len(df) == 2
            assert list(df.columns) == ["id", "amount", "order_date"]

        finally:
            # Dispose engine to release file lock on Windows
            engine = get_engine("main_db", f"sqlite:///{db_path}")
            engine.dispose()
            clear_engines()
            os.unlink(db_path)

    def test_data_fetcher_missing_source(self):
        """DataFetcher with empty data_sources should leave data dict empty."""
        databases_config = {}
        ctx = PipelineContext()
        ctx["report_config"] = {"data_sources": []}

        agent = DataFetcher(name="test_fetcher", databases_config=databases_config)
        result = agent.execute(ctx)

        assert result["data"] == {}

    def test_data_fetcher_sql_with_template_vars(self):
        """DataFetcher should render Jinja2 templates with merged params."""
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        db_path = tmp.name

        try:
            conn = sqlite3.connect(db_path)
            conn.execute(
                "CREATE TABLE orders (id INTEGER, amount REAL, order_date TEXT)"
            )
            conn.execute("INSERT INTO orders VALUES (1, 99.5, '2024-01-01')")
            conn.execute("INSERT INTO orders VALUES (2, 200.0, '2024-01-02')")
            conn.execute("INSERT INTO orders VALUES (3, 50.0, '2024-01-03')")
            conn.commit()
            conn.close()

            url = f"sqlite:///{db_path}"
            databases_config = {
                "main_db": {"url": url},
            }

            ctx = PipelineContext()
            ctx["params"] = {"min_amount": 100}
            ctx["report_config"] = {
                "data_sources": [
                    {
                        "name": "big_orders",
                        "db": "main_db",
                        "sql": "SELECT * FROM orders WHERE amount > {{ min_amount }}",
                    }
                ]
            }

            agent = DataFetcher(name="test_fetcher", databases_config=databases_config)
            result = agent.execute(ctx)

            df = result["data"]["big_orders"]
            assert len(df) == 1
            assert df.iloc[0]["amount"] == 200.0

        finally:
            # Dispose engine to release file lock on Windows
            engine = get_engine("main_db", f"sqlite:///{db_path}")
            engine.dispose()
            clear_engines()
            os.unlink(db_path)

    def test_data_fetcher_raises_on_bad_db(self):
        """DataFetcher should raise DataFetchError when db name is not in config."""
        databases_config = {}
        ctx = PipelineContext()
        ctx["report_config"] = {
            "data_sources": [
                {
                    "name": "orders",
                    "db": "nonexistent_db",
                    "sql": "SELECT 1",
                }
            ]
        }

        agent = DataFetcher(name="test_fetcher", databases_config=databases_config)
        with pytest.raises(DataFetchError):
            agent.execute(ctx)
