"""Tests for agents.report_generator module."""

import os
import tempfile

import pandas as pd
import pytest

from agents.base import PipelineContext
from agents.report_generator import ReportGenerator


class TestReportGenerator:
    """Tests for the ReportGenerator agent."""

    def _make_context(self):
        """Create a PipelineContext with sample sales and product data."""
        sales_df = pd.DataFrame(
            {
                "dt": ["2024-01-01", "2024-01-02"],
                "order_count": [10, 15],
                "total_amount": [1000.0, 1500.0],
            }
        )
        products_df = pd.DataFrame(
            {
                "product_name": ["Widget A", "Widget B"],
                "revenue": [500.0, 800.0],
                "order_count": [5, 10],
            }
        )

        ctx = PipelineContext()
        ctx["data"]["sales_summary"] = sales_df
        ctx["data"]["top_products"] = products_df
        ctx["report_config"] = {
            "report_name": "Test Sales Report",
            "kpis": [
                {
                    "name": "Orders",
                    "source": "sales_summary",
                    "column": "order_count",
                    "aggregation": "sum",
                    "compare": "yesterday",
                },
                {
                    "name": "GMV",
                    "source": "sales_summary",
                    "column": "total_amount",
                    "aggregation": "sum",
                    "format": "¥{:,.2f}",
                    "compare": "yesterday",
                },
            ],
            "charts": [
                {
                    "type": "line",
                    "title": "7-Day GMV Trend",
                    "source": "sales_summary",
                    "x": "dt",
                    "y": "total_amount",
                },
                {
                    "type": "bar",
                    "title": "Top Products",
                    "source": "top_products",
                    "x": "product_name",
                    "y": "revenue",
                },
            ],
        }
        return ctx

    def test_report_generator_creates_html(self):
        """ReportGenerator should produce an HTML file containing the report name and KPI values."""
        ctx = self._make_context()

        with tempfile.TemporaryDirectory() as tmpdir:
            template_dir = os.path.join(os.path.dirname(__file__), "..", "templates")
            agent = ReportGenerator(
                name="test_report_gen",
                template_dir=template_dir,
                output_dir=tmpdir,
            )
            result = agent.execute(ctx)

            # Verify report_path was stored
            report_path = result["report_path"]
            assert report_path is not None
            assert os.path.isfile(report_path)

            # Read the HTML and verify content
            html = open(report_path, encoding="utf-8").read()
            assert "Test Sales Report" in html
            # KPI display values should appear
            assert "Orders" in html
            assert "GMV" in html

    def test_report_generator_computes_kpis(self):
        """ReportGenerator should compute KPIs and store them in context."""
        ctx = self._make_context()

        with tempfile.TemporaryDirectory() as tmpdir:
            template_dir = os.path.join(os.path.dirname(__file__), "..", "templates")
            agent = ReportGenerator(
                name="test_report_gen",
                template_dir=template_dir,
                output_dir=tmpdir,
            )
            result = agent.execute(ctx)

            kpis = result["kpis"]
            assert isinstance(kpis, list)
            assert len(kpis) == 2

            # First KPI: Orders = sum(10, 15) = 25
            orders_kpi = kpis[0]
            assert orders_kpi["name"] == "Orders"
            assert orders_kpi["value"] == 25
            assert orders_kpi["display_value"] == "25"

            # Second KPI: GMV = sum(1000, 1500) = 2500
            gmv_kpi = kpis[1]
            assert gmv_kpi["name"] == "GMV"
            assert gmv_kpi["value"] == 2500.0
            assert "2,500" in gmv_kpi["display_value"]

    def test_report_generator_renders_charts(self):
        """ReportGenerator should render charts and store them in context."""
        ctx = self._make_context()

        with tempfile.TemporaryDirectory() as tmpdir:
            template_dir = os.path.join(os.path.dirname(__file__), "..", "templates")
            agent = ReportGenerator(
                name="test_report_gen",
                template_dir=template_dir,
                output_dir=tmpdir,
            )
            result = agent.execute(ctx)

            charts = result.get("charts", [])
            assert len(charts) == 2
            assert charts[0]["id"].startswith("chart_0_")
            assert charts[0]["title"] == "7-Day GMV Trend"
            assert "<div" in charts[0]["html"] or "<script" in charts[0]["html"]
            assert charts[1]["id"].startswith("chart_1_")
            assert charts[1]["title"] == "Top Products"

    def test_report_generator_kpi_change_str(self):
        """ReportGenerator should compute change percentage for KPIs with compare=yesterday."""
        ctx = self._make_context()

        with tempfile.TemporaryDirectory() as tmpdir:
            template_dir = os.path.join(os.path.dirname(__file__), "..", "templates")
            agent = ReportGenerator(
                name="test_report_gen",
                template_dir=template_dir,
                output_dir=tmpdir,
            )
            result = agent.execute(ctx)

            kpis = result["kpis"]
            # Orders: yesterday=10, today=15 => change = 50%
            assert kpis[0]["change"] == pytest.approx(50.0)
            assert "50" in kpis[0]["change_str"]

            # GMV: yesterday=1000, today=1500 => change = 50%
            assert kpis[1]["change"] == pytest.approx(50.0)
