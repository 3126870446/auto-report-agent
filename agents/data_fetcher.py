"""DataFetcher agent -- fetches data from configured databases via SQL queries."""

import pandas as pd
from jinja2 import Template

from agents.base import BaseAgent, PipelineContext
from utils.db_engine import get_engine
from utils.exceptions import DataFetchError


class DataFetcher(BaseAgent):
    """Agent that executes SQL queries against configured databases.

    For each data source defined in ``report_config["data_sources"]``, this
    agent:
      1. Merges template variables (context params + source-specific params).
      2. Renders the SQL template using Jinja2.
      3. Obtains a SQLAlchemy engine from the database configuration.
      4. Executes the query via ``pd.read_sql()``.
      5. Stores the resulting DataFrame in ``context["data"][source_name]``.
    """

    def __init__(self, name: str, databases_config: dict):
        super().__init__(name)
        self.databases_config = databases_config

    def execute(self, context: PipelineContext) -> PipelineContext:
        data_sources = context.get("report_config", {}).get("data_sources", [])

        for source in data_sources:
            source_name = source["name"]
            db_name = source.get("database", source.get("db"))
            sql_template = source.get("sql_template", source.get("sql"))

            # 1. Merge global params with source-specific params
            # Source params may reference global vars (e.g. start_date: "{{ yesterday }}"),
            # so render them against the global params first.
            global_params = context.get("params", {})
            raw_source_params = source.get("params", {})
            rendered_source_params = {
                k: Template(str(v)).render(**global_params) for k, v in raw_source_params.items()
            }
            merged_params = {**global_params, **rendered_source_params}

            # 2. Render SQL template
            rendered_sql = Template(sql_template).render(**merged_params)
            self.logger.debug("[%s] Rendered SQL for '%s': %s", self.name, source_name, rendered_sql)

            # 3. Get engine
            db_config = self.databases_config.get(db_name)
            if db_config is None:
                raise DataFetchError(
                    f"Database '{db_name}' not found in databases_config for source '{source_name}'"
                )

            try:
                engine = get_engine(db_name, db_config["url"])
            except Exception as exc:
                raise DataFetchError(
                    f"Failed to create engine for database '{db_name}': {exc}"
                ) from exc

            # 4. Execute query
            try:
                df = pd.read_sql(rendered_sql, engine)
            except Exception as exc:
                raise DataFetchError(
                    f"Failed to execute query for source '{source_name}': {exc}"
                ) from exc

            # 5. Store result
            context["data"][source_name] = df
            self.logger.info("[%s] Fetched %d rows from '%s'", self.name, len(df), source_name)

        return context
