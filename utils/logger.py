"""Logging configuration for the auto-report-agent system."""

import logging
import os
from logging.handlers import RotatingFileHandler


def setup_logger(
    name: str = "auto_report",
    log_dir: str = "logs",
    level: int = logging.DEBUG,
    max_bytes: int = 10 * 1024 * 1024,  # 10 MB
    backup_count: int = 30,
) -> logging.Logger:
    """Create and configure a logger with rotating file and console handlers.

    Args:
        name: Logger name.
        log_dir: Directory for log files.
        level: Logging level.
        max_bytes: Max size per log file before rotation (default 10MB).
        backup_count: Number of rotated backup files to keep (default 30).

    Returns:
        Configured logging.Logger instance.
    """
    os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Avoid adding duplicate handlers if setup_logger is called multiple times
    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    # Rotating file handler
    log_file = os.path.join(log_dir, f"{name}.log")
    file_handler = RotatingFileHandler(
        log_file, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger
