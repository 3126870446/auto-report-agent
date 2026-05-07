"""DataCleaner agent -- applies cleaning rules to DataFrames in the pipeline context."""

import pandas as pd

from agents.base import BaseAgent, PipelineContext
from utils.exceptions import DataCleanError


class DataCleaner(BaseAgent):
    """Agent that applies configurable cleaning rules to DataFrames.

    For each source_name listed in ``report_config["cleaning_rules"]``,
    the agent iterates over the rule list and applies each action to the
    corresponding DataFrame stored in ``context["data"][source_name]``.

    Supported actions:
      - ``fillna``         -- fill NaN with a scalar value
      - ``cast_type``      -- cast column to int / float / str
      - ``clip_outliers``  -- IQR-based clipping with configurable factor
      - ``drop_duplicates`` -- optionally on a subset of columns
      - ``rename_columns`` -- rename via a mapping dict
    """

    def execute(self, context: PipelineContext) -> PipelineContext:
        cleaning_rules = context.get("report_config", {}).get("cleaning_rules", {})

        for source_name, rules in cleaning_rules.items():
            if source_name not in context["data"]:
                self.logger.warning(
                    "[%s] Source '%s' not found in data, skipping",
                    self.name,
                    source_name,
                )
                continue

            df = context["data"][source_name]

            for rule in rules:
                action = rule.get("action")
                if action is None:
                    self.logger.warning(
                        "[%s] Rule missing 'action' key, skipping: %s",
                        self.name,
                        rule,
                    )
                    continue

                handler = self._get_handler(action)
                if handler is None:
                    self.logger.warning(
                        "[%s] Unknown cleaning action '%s', skipping",
                        self.name,
                        action,
                    )
                    continue

                try:
                    df = handler(df, rule)
                except Exception as exc:
                    raise DataCleanError(
                        f"Error applying action '{action}' to source "
                        f"'{source_name}': {exc}"
                    ) from exc

            context["data"][source_name] = df

        return context

    # ------------------------------------------------------------------
    # Handler dispatch
    # ------------------------------------------------------------------

    @staticmethod
    def _get_handler(action: str):
        """Return the handler callable for *action*, or ``None`` if unknown."""
        handlers = {
            "fillna": DataCleaner._action_fillna,
            "cast_type": DataCleaner._action_cast_type,
            "clip_outliers": DataCleaner._action_clip_outliers,
            "drop_duplicates": DataCleaner._action_drop_duplicates,
            "rename_columns": DataCleaner._action_rename_columns,
        }
        return handlers.get(action)

    # ------------------------------------------------------------------
    # Individual action handlers
    # ------------------------------------------------------------------

    @staticmethod
    def _action_fillna(df: pd.DataFrame, rule: dict) -> pd.DataFrame:
        """Fill NaN values in *column* with *value*."""
        column = rule["column"]
        if column not in df.columns:
            return df
        value = rule["value"]
        df[column] = df[column].fillna(value)
        return df

    @staticmethod
    def _action_cast_type(df: pd.DataFrame, rule: dict) -> pd.DataFrame:
        """Cast *column* to the requested *dtype* (int/float/str)."""
        column = rule["column"]
        if column not in df.columns:
            return df
        dtype = rule["dtype"]
        if dtype == "int":
            df[column] = df[column].fillna(0).astype(int)
        elif dtype == "float":
            df[column] = df[column].astype(float)
        elif dtype == "str":
            df[column] = df[column].astype(str)
        else:
            df[column] = df[column].astype(dtype)
        return df

    @staticmethod
    def _action_clip_outliers(df: pd.DataFrame, rule: dict) -> pd.DataFrame:
        """Clip outliers using the IQR method with configurable *factor*."""
        column = rule["column"]
        if column not in df.columns:
            return df
        factor = rule.get("factor", 1.5)
        q1 = df[column].quantile(0.25)
        q3 = df[column].quantile(0.75)
        iqr = q3 - q1
        lower = q1 - factor * iqr
        upper = q3 + factor * iqr
        df[column] = df[column].clip(lower=lower, upper=upper)
        return df

    @staticmethod
    def _action_drop_duplicates(df: pd.DataFrame, rule: dict) -> pd.DataFrame:
        """Drop duplicate rows, optionally considering only *subset* columns."""
        subset = rule.get("subset")
        return df.drop_duplicates(subset=subset).reset_index(drop=True)

    @staticmethod
    def _action_rename_columns(df: pd.DataFrame, rule: dict) -> pd.DataFrame:
        """Rename columns using the *mapping* dict."""
        mapping = rule["mapping"]
        return df.rename(columns=mapping)
