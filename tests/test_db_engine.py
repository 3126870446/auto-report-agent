"""Tests for utils.db_engine module."""

from sqlalchemy import text

from utils.db_engine import get_engine, clear_engines, load_engines_from_config
from utils.exceptions import ConfigError


class TestGetEngine:
    """Tests for the get_engine function."""

    def setup_method(self):
        """Clear engine cache before each test."""
        clear_engines()

    def teardown_method(self):
        """Clear engine cache after each test."""
        clear_engines()

    def test_get_engine_sqlite(self):
        """Should create a working SQLite engine with check_same_thread=False."""
        engine = get_engine("test_sqlite", "sqlite:///:memory:")

        assert engine is not None
        assert str(engine.url).startswith("sqlite")

        # Verify the engine actually works by running a simple query
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            assert result.scalar() == 1

    def test_get_engine_caches(self):
        """Should return the same engine instance for the same name."""
        engine1 = get_engine("cached", "sqlite:///:memory:")
        engine2 = get_engine("cached", "sqlite:///:memory:")

        assert engine1 is engine2


class TestLoadEnginesFromConfig:
    """Tests for load_engines_from_config."""

    def setup_method(self):
        clear_engines()

    def teardown_method(self):
        clear_engines()

    def test_load_engines_from_config(self):
        """Should load engines from a config dict."""
        config = {
            "mydb": {"url": "sqlite:///:memory:"},
        }
        engines = load_engines_from_config(config)
        assert "mydb" in engines

    def test_load_engines_missing_url(self):
        """Should raise ConfigError when url is missing."""
        config = {
            "bad": {"driver": "sqlite"},
        }
        import pytest
        with pytest.raises(ConfigError, match="missing required 'url'"):
            load_engines_from_config(config)
