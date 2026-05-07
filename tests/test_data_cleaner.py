"""Tests for agents.data_cleaner module."""

import numpy as np
import pandas as pd
import pytest

from agents.base import PipelineContext
from agents.data_cleaner import DataCleaner


class TestDataCleaner:
    """Tests for the DataCleaner agent."""

    def test_fillna(self):
        """fillna rule should replace NaN values in the specified column."""
        df = pd.DataFrame({"a": [1.0, np.nan, 3.0], "b": [4, 5, 6]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"column": "a", "action": "fillna", "value": 0},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        assert result["data"]["src"]["a"].isna().sum() == 0
        assert list(result["data"]["src"]["a"]) == [1.0, 0.0, 3.0]
        # Column b should be untouched
        assert list(result["data"]["src"]["b"]) == [4, 5, 6]

    def test_cast_type(self):
        """cast_type to int should fillna(0) first, then cast the column dtype."""
        df = pd.DataFrame({"price": [1.5, 2.7, np.nan]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"column": "price", "action": "cast_type", "dtype": "int"},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        assert result["data"]["src"]["price"].dtype == np.int64
        assert list(result["data"]["src"]["price"]) == [1, 2, 0]

    def test_no_rules(self):
        """Empty cleaning_rules should leave data unchanged."""
        df = pd.DataFrame({"x": [1, 2, 3], "y": [4.0, 5.0, 6.0]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df.copy()
        ctx["report_config"] = {"cleaning_rules": {}}

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        assert list(result["data"]["src"]["x"]) == [1, 2, 3]
        assert list(result["data"]["src"]["y"]) == [4.0, 5.0, 6.0]

    def test_cast_type_to_float(self):
        """cast_type to float should convert an int column to float."""
        df = pd.DataFrame({"val": [1, 2, 3]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"column": "val", "action": "cast_type", "dtype": "float"},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        assert result["data"]["src"]["val"].dtype == np.float64

    def test_cast_type_to_str(self):
        """cast_type to str should convert a column to string dtype."""
        df = pd.DataFrame({"code": [101, 102, 103]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"column": "code", "action": "cast_type", "dtype": "str"},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        assert pd.api.types.is_string_dtype(result["data"]["src"]["code"])
        assert list(result["data"]["src"]["code"]) == ["101", "102", "103"]

    def test_clip_outliers(self):
        """clip_outliers should clip values outside the IQR range."""
        # Q1=10, Q3=20, IQR=10, factor=1.5 -> lower=-5, upper=35
        df = pd.DataFrame({"val": [10, 15, 20, 100, -50]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"column": "val", "action": "clip_outliers", "factor": 1.5},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        clipped = result["data"]["src"]["val"]
        assert clipped.iloc[3] <= 35  # 100 clipped down
        assert clipped.iloc[4] >= -5  # -50 clipped up

    def test_drop_duplicates(self):
        """drop_duplicates should remove duplicate rows."""
        df = pd.DataFrame({"a": [1, 1, 2, 3], "b": ["x", "x", "y", "z"]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"action": "drop_duplicates"},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        assert len(result["data"]["src"]) == 3

    def test_drop_duplicates_with_subset(self):
        """drop_duplicates with subset should only consider specified columns."""
        df = pd.DataFrame({"a": [1, 1, 2], "b": ["x", "y", "z"]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"action": "drop_duplicates", "subset": ["a"]},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        assert len(result["data"]["src"]) == 2

    def test_rename_columns(self):
        """rename_columns should apply the mapping dict to rename DataFrame columns."""
        df = pd.DataFrame({"old_a": [1, 2], "old_b": [3, 4]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"action": "rename_columns", "mapping": {"old_a": "new_a", "old_b": "new_b"}},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        assert list(result["data"]["src"].columns) == ["new_a", "new_b"]

    def test_missing_column_skips_with_warning(self):
        """If a rule references a column not in the DataFrame, log warning and skip."""
        df = pd.DataFrame({"a": [1, 2]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"column": "nonexistent", "action": "fillna", "value": 0},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        # DataFrame should be unchanged
        assert list(result["data"]["src"]["a"]) == [1, 2]

    def test_unknown_action_skips(self):
        """Unknown action should log warning and skip."""
        df = pd.DataFrame({"a": [1, 2]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"column": "a", "action": "unknown_action"},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        # DataFrame should be unchanged
        assert list(result["data"]["src"]["a"]) == [1, 2]

    def test_skip_source_not_in_data(self):
        """Rules for a source_name not present in context data should be skipped."""
        ctx = PipelineContext()
        ctx["data"]["existing_src"] = pd.DataFrame({"x": [1]})
        ctx["report_config"] = {
            "cleaning_rules": {
                "missing_src": [
                    {"column": "x", "action": "fillna", "value": 0},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        # existing_src should be untouched
        assert "existing_src" in result["data"]
        assert list(result["data"]["existing_src"]["x"]) == [1]

    def test_multiple_rules_applied_in_order(self):
        """Multiple rules for the same source should be applied sequentially."""
        df = pd.DataFrame({"a": [1.0, np.nan, 3.5]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df
        ctx["report_config"] = {
            "cleaning_rules": {
                "src": [
                    {"column": "a", "action": "fillna", "value": 0},
                    {"column": "a", "action": "cast_type", "dtype": "int"},
                ]
            }
        }

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        assert result["data"]["src"]["a"].dtype == np.int64
        assert list(result["data"]["src"]["a"]) == [1, 0, 3]

    def test_cleaning_rules_key_missing(self):
        """If report_config has no cleaning_rules key, data passes through unchanged."""
        df = pd.DataFrame({"x": [1, 2, 3]})
        ctx = PipelineContext()
        ctx["data"]["src"] = df.copy()
        ctx["report_config"] = {}

        agent = DataCleaner(name="cleaner")
        result = agent.execute(ctx)

        assert list(result["data"]["src"]["x"]) == [1, 2, 3]
