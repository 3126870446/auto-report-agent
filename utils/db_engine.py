"""Database engine management for the auto-report-agent system."""

from typing import Any

from sqlalchemy import create_engine, Engine

from utils.exceptions import ConfigError

# Module-level engine cache: name -> Engine
_engine_cache: dict[str, Engine] = {}


def get_engine(name: str, url: str, **kwargs: Any) -> Engine:
    """Create or retrieve a cached SQLAlchemy engine.

    Args:
        name: Logical name for the engine (used as cache key).
        url: SQLAlchemy connection URL.
        **kwargs: Extra keyword arguments passed to create_engine.

    Returns:
        SQLAlchemy Engine instance.
    """
    if name in _engine_cache:
        return _engine_cache[name]

    engine_kwargs = dict(kwargs)

    # SQLite requires check_same_thread=False for multi-threaded use
    if url.startswith("sqlite"):
        connect_args = engine_kwargs.setdefault("connect_args", {})
        connect_args.setdefault("check_same_thread", False)

    engine = create_engine(url, **engine_kwargs)
    _engine_cache[name] = engine
    return engine


def load_engines_from_config(databases_config: dict[str, dict[str, Any]]) -> dict[str, Engine]:
    """Batch-load engines from a configuration dictionary.

    Args:
        databases_config: Mapping of engine name -> dict with at least 'url' key,
                          plus optional extra create_engine kwargs.

    Returns:
        Dict mapping engine name to Engine instance.

    Raises:
        ConfigError: If an entry is missing the 'url' key.
    """
    engines: dict[str, Engine] = {}
    for name, cfg in databases_config.items():
        if "url" not in cfg:
            raise ConfigError(f"Database config '{name}' is missing required 'url' key")
        url = cfg["url"]
        extra_kwargs = {k: v for k, v in cfg.items() if k != "url"}
        engines[name] = get_engine(name, url, **extra_kwargs)
    return engines


def clear_engines() -> None:
    """Clear the engine cache. Primarily useful for testing."""
    _engine_cache.clear()
