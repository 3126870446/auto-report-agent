"""Tests for utils.logger module."""

import logging
import os
import shutil
import tempfile

from utils.logger import setup_logger


class TestSetupLogger:
    """Tests for the setup_logger function."""

    def setup_method(self):
        """Create a temporary directory for each test."""
        self.tmp_dir = tempfile.mkdtemp()
        # Reset any previously configured loggers to avoid handler leaks
        for name in ("test_logger", "auto_report"):
            lg = logging.getLogger(name)
            lg.handlers.clear()

    def teardown_method(self):
        """Clean up temporary directory after each test."""
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_setup_logger_creates_logger(self):
        """Logger should have the correct name, level, and at least 2 handlers."""
        logger = setup_logger(name="test_logger", log_dir=self.tmp_dir)

        assert isinstance(logger, logging.Logger)
        assert logger.name == "test_logger"
        assert logger.level == logging.DEBUG
        assert len(logger.handlers) >= 2

        handler_types = [type(h).__name__ for h in logger.handlers]
        assert "RotatingFileHandler" in handler_types
        assert "StreamHandler" in handler_types

    def test_logger_writes_to_file(self):
        """Log file should be created and message should be written."""
        logger = setup_logger(name="test_logger", log_dir=self.tmp_dir)

        test_message = "hello from test_logger_writes_to_file"
        logger.info(test_message)

        # Force flush all handlers
        for handler in logger.handlers:
            handler.flush()

        log_file = os.path.join(self.tmp_dir, "test_logger.log")
        assert os.path.exists(log_file)

        with open(log_file, encoding="utf-8") as f:
            content = f.read()
        assert test_message in content
