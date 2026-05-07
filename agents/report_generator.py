"""ReportGenerator agent -- renders KPIs, charts, and HTML reports."""

import os
import re
import uuid
from datetime import date

import pandas as pd
from jinja2 import Environment, FileSystemLoader
from pyecharts.charts import Bar, Line, Pie
from pyecharts.commons.utils import JsCode
import pyecharts.options as opts

from agents.base import BaseAgent, PipelineContext
from utils.exceptions import ReportGenerateError


class ReportGenerator(BaseAgent):
    """Agent that computes KPIs, renders PyEcharts charts, and produces an HTML report.

    Reads ``report_config`` from the pipeline context for KPI definitions and
    chart specifications, then renders everything into a self-contained HTML
    file using a Jinja2 template.
    """

    def __init__(self, name: str, template_dir: str = "templates", output_dir: str = "output"):
        super().__init__(name)
        self.template_dir = template_dir
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def execute(self, context: PipelineContext) -> PipelineContext:
        config = context.get("report_config", {})
        report_name = config.get("report_name", "Report")

        # 1. Compute KPIs
        kpi_configs = config.get("kpis", [])
        kpis = self._compute_kpis(kpi_configs, context.get("data", {}))
        context["kpis"] = kpis

        # 2. Render charts
        chart_configs = config.get("charts", [])
        charts = self._render_charts(chart_configs, context.get("data", {}))
        context["charts"] = charts

        # 3. Render HTML
        html = self._render_html(report_name, kpis, charts)

        # 4. Save to file
        safe_name = report_name.replace(" ", "_")
        filename = f"{safe_name}_{date.today().isoformat()}.html"
        report_path = os.path.join(self.output_dir, filename)
        try:
            with open(report_path, "w", encoding="utf-8") as fh:
                fh.write(html)
        except OSError as exc:
            raise ReportGenerateError(f"Failed to write report to '{report_path}': {exc}") from exc

        context["report_path"] = report_path
        self.logger.info("[%s] Report saved to '%s'", self.name, report_path)
        return context

    # ------------------------------------------------------------------
    # KPI computation
    # ------------------------------------------------------------------

    def _compute_kpis(self, kpi_configs: list, data: dict) -> list:
        """Compute KPI values from the source DataFrames.

        Returns a list of dicts with keys: name, value, display_value, change, change_str.
        """
        results = []
        for cfg in kpi_configs:
            name = cfg["name"]
            source = cfg["source"]
            column = cfg["column"]
            aggregation = cfg.get("aggregation", "sum")
            fmt = cfg.get("format")
            compare = cfg.get("compare")

            df = data.get(source)
            if df is None or df.empty:
                results.append({
                    "name": name, "value": None, "display_value": "N/A",
                    "change": None, "change_str": "",
                })
                continue

            # Compute aggregation
            value = self._aggregate(df[column], aggregation)

            # Format display value
            if fmt:
                try:
                    display_value = fmt.format(value)
                except (ValueError, KeyError):
                    display_value = str(value)
            else:
                display_value = str(value)

            # Compute change vs yesterday
            change = None
            change_str = ""
            if compare == "yesterday" and len(df) >= 2:
                yesterday_val = self._aggregate(df[column].iloc[[-2]], aggregation)
                today_val = self._aggregate(df[column].iloc[[-1]], aggregation)
                if yesterday_val and yesterday_val != 0:
                    change = ((today_val - yesterday_val) / yesterday_val) * 100
                    arrow = "↑" if change >= 0 else "↓"
                    change_str = f"{arrow} {abs(change):.1f}%"

            results.append({
                "name": name,
                "value": value,
                "display_value": display_value,
                "change": change,
                "change_str": change_str,
            })
        return results

    @staticmethod
    def _aggregate(series: pd.Series, method: str):
        """Apply an aggregation method to a pandas Series."""
        agg_map = {
            "sum": series.sum,
            "mean": series.mean,
            "count": series.count,
            "max": series.max,
            "min": series.min,
        }
        fn = agg_map.get(method)
        if fn is None:
            raise ReportGenerateError(f"Unknown aggregation method: '{method}'")
        return fn()

    # ------------------------------------------------------------------
    # Chart rendering
    # ------------------------------------------------------------------

    def _render_charts(self, chart_configs: list, data: dict) -> list:
        """Render each chart config into embeddable HTML via PyEcharts."""
        results = []
        for idx, cfg in enumerate(chart_configs):
            chart_type = cfg["type"]
            title = cfg.get("title", "")
            source = cfg.get("source")
            df = data.get(source)

            if df is None or df.empty:
                self.logger.warning("[%s] Skipping chart '%s': no data for source '%s'", self.name, title, source)
                continue

            chart_id = f"chart_{idx}_{uuid.uuid4().hex[:8]}"

            try:
                if chart_type == "line":
                    chart_html = self._make_line(df, cfg, chart_id)
                elif chart_type == "bar":
                    chart_html = self._make_bar(df, cfg, chart_id)
                elif chart_type == "pie":
                    chart_html = self._make_pie(df, cfg, chart_id)
                else:
                    self.logger.warning("[%s] Unknown chart type '%s', skipping", self.name, chart_type)
                    continue
            except Exception as exc:
                self.logger.error("[%s] Failed to render chart '%s': %s", self.name, title, exc)
                raise ReportGenerateError(f"Failed to render chart '{title}': {exc}") from exc

            results.append({
                "id": chart_id,
                "title": title,
                "html": chart_html,
            })
        return results

    @staticmethod
    def _extract_chart_snippet(full_html: str, chart_id: str) -> str:
        """Extract just the <div> and <script> from PyEcharts full-page output.

        PyEcharts render_embed() returns a complete HTML document. We only need
        the chart container div and its initialization script.
        """
        # Extract the <div ...>...</div>
        div_match = re.search(r'(<div\s+id="[^"]*"[^>]*>.*?</div>)', full_html, re.DOTALL)
        # Extract the <script>...</script>
        script_match = re.search(r'(<script>.*?</script>)', full_html, re.DOTALL)

        parts = []
        if div_match:
            div_html = div_match.group(1)
            # Replace the random PyEcharts ID with our deterministic chart_id
            div_html = re.sub(r'id="[^"]*"', f'id="{chart_id}"', div_html)
            # Force 100% width, remove hardcoded px width
            div_html = re.sub(r'width:\s*\d+px', 'width:100%', div_html)
            parts.append(div_html)
        if script_match:
            script_html = script_match.group(1)
            # Replace the old ID references in the script with our chart_id
            old_id_match = re.search(r"getElementById\('([^']+)'\)", script_html)
            if old_id_match:
                old_id = old_id_match.group(1)
                script_html = script_html.replace(old_id, chart_id)
            parts.append(script_html)

        return "\n".join(parts)

    def _make_line(self, df: pd.DataFrame, cfg: dict, chart_id: str) -> str:
        """Create a smooth line chart."""
        days = cfg.get("days")
        if days:
            df = df.tail(days)

        x_data = df[cfg["x"]].astype(str).tolist()
        y_data = df[cfg["y"]].tolist()

        c = Line()
        c.add_xaxis(x_data)
        c.add_yaxis(cfg["y"], y_data, is_smooth=True)
        c.set_global_opts(
            title_opts=opts.TitleOpts(title=""),
            tooltip_opts=opts.TooltipOpts(trigger="axis"),
        )
        full_html = c.render_embed()
        return self._extract_chart_snippet(full_html, chart_id)

    def _make_bar(self, df: pd.DataFrame, cfg: dict, chart_id: str) -> str:
        """Create a bar chart with rotated x-axis labels and abbreviated values."""
        x_data = df[cfg["x"]].astype(str).tolist()
        y_data = df[cfg["y"]].tolist()

        c = Bar()
        c.add_xaxis(x_data)
        c.add_yaxis(cfg["y"], y_data)
        c.set_global_opts(
            title_opts=opts.TitleOpts(title=""),
            xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=30)),
        )
        c.set_series_opts(
            label_opts=opts.LabelOpts(
                position="top",
                formatter=JsCode(
                    "function(p){var v=p.value;if(v>=1e8)return(v/1e8).toFixed(1)+'亿';"
                    "if(v>=1e4)return(v/1e4).toFixed(1)+'万';"
                    "if(v>=1e3)return(v/1e3).toFixed(1)+'K';"
                    "return v%1===0?v:v.toFixed(1);}"
                ),
            ),
        )
        full_html = c.render_embed()
        return self._extract_chart_snippet(full_html, chart_id)

    def _make_pie(self, df: pd.DataFrame, cfg: dict, chart_id: str) -> str:
        """Create a pie chart with percentage labels."""
        names = df[cfg["name_col"]].tolist()
        values = df[cfg["value_col"]].tolist()
        data_pair = [list(z) for z in zip(names, values)]

        c = Pie()
        c.add("", data_pair)
        c.set_global_opts(title_opts=opts.TitleOpts(title=""))
        c.set_series_opts(label_opts=opts.LabelOpts(formatter="{b}: {d}%"))
        full_html = c.render_embed()
        return self._extract_chart_snippet(full_html, chart_id)

    # ------------------------------------------------------------------
    # HTML rendering
    # ------------------------------------------------------------------

    def _render_html(self, report_name: str, kpis: list, charts: list) -> str:
        """Render the final HTML report via Jinja2."""
        env = Environment(loader=FileSystemLoader(self.template_dir))
        try:
            template = env.get_template("report.html.j2")
        except Exception as exc:
            raise ReportGenerateError(f"Failed to load template 'report.html.j2': {exc}") from exc

        return template.render(
            report_name=report_name,
            date=date.today().isoformat(),
            kpi_list=kpis,
            charts_html=charts,
        )
