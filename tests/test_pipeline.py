"""Integration test for the PipelineOrchestrator."""

import os
import sqlite3
import tempfile

import pytest

from agents.base import PipelineContext
from orchestrator import PipelineOrchestrator
from utils.db_engine import clear_engines, get_engine


class TestPipelineOrchestrator:
    """End-to-end test: SQLite -> DataFetcher -> DataCleaner -> ReportGenerator -> PushSender."""

    def setup_method(self):
        clear_engines()

    def teardown_method(self):
        clear_engines()

    def test_full_pipeline_produces_html_report(self):
        """Run the full pipeline with a temp SQLite DB and verify an HTML report is created."""
        tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp_db.close()
        db_path = tmp_db.name

        tmp_output = tempfile.mkdtemp()

        try:
            # --- Seed the database ---
            conn = sqlite3.connect(db_path)
            conn.execute(
                """
                CREATE TABLE orders (
                    id INTEGER PRIMARY KEY,
                    amount REAL,
                    order_date TEXT,
                    product_name TEXT
                )
                """
            )
            conn.execute(
                "INSERT INTO orders (amount, order_date, product_name) VALUES (100.0, '2024-01-01', 'Widget')"
            )
            conn.execute(
                "INSERT INTO orders (amount, order_date, product_name) VALUES (200.0, '2024-01-02', 'Gadget')"
            )
            conn.commit()
            conn.close()

            url = f"sqlite:///{db_path}"

            # --- Build configs ---
            databases_config = {
                "connections": {
                    "test_db": {"url": url},
                }
            }

            channels_config = {
                "channels": {}
            }

            report_config = {
                "report_name": "Integration Test Report",
                "data_sources": [
                    {
                        "name": "daily_totals",
                        "database": "test_db",
                        "sql": (
                            "SELECT order_date, SUM(amount) as total_amount "
                            "FROM orders GROUP BY order_date"
                        ),
                    }
                ],
                "cleaning_rules": {},
                "kpis": [
                    {
                        "name": "Total Revenue",
                        "source": "daily_totals",
                        "column": "total_amount",
                        "aggregation": "sum",
                        "format": "{:,.2f}",
                    }
                ],
                "charts": [],
            }

            template_dir = os.path.join(os.path.dirname(__file__), "..", "templates")

            # --- Run orchestrator ---
            orchestrator = PipelineOrchestrator(
                report_config=report_config,
                databases_config=databases_config,
                channels_config=channels_config,
                template_dir=template_dir,
                output_dir=tmp_output,
            )
            context = orchestrator.run()

            # --- Verify report was created ---
            report_path = context.get("report_path")
            assert report_path is not None, "report_path should be set in context"
            assert os.path.isfile(report_path), f"Report file should exist at {report_path}"
            assert report_path.endswith(".html")

            html = open(report_path, encoding="utf-8").read()
            assert "Integration Test Report" in html
            assert "Total Revenue" in html

            # --- Verify data was fetched ---
            assert "daily_totals" in context["data"]
            df = context["data"]["daily_totals"]
            assert len(df) == 2

            # --- Verify KPIs were computed ---
            kpis = context.get("kpis", [])
            assert len(kpis) == 1
            assert kpis[0]["name"] == "Total Revenue"
            assert kpis[0]["value"] == 300.0

            # --- Verify push was skipped (no channel configured) ---
            push_result = context.get("push_result", {})
            assert push_result.get("success") is False

        finally:
            # Clean up: dispose engine to release file lock on Windows
            try:
                engine = get_engine("test_db", url)
                engine.dispose()
            except Exception:
                pass
            clear_engines()

            if os.path.exists(db_path):
                os.unlink(db_path)
