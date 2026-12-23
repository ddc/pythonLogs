import logging
import os
import pytest
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pythonlogs import LogLevel
from pythonlogs.basic import BasicLogger
from pythonlogs.core.factory import clear_logger_registry


class TestBasicLogger:
    """Test BasicLogger functionality."""

    def setup_method(self):
        """Set up test fixtures before each test method."""
        clear_logger_registry()

    def teardown_method(self):
        """Clean up after each test method."""
        clear_logger_registry()

    def test_basic_logger_initialization(self):
        """Test BasicLogger initialization with default parameters."""
        basic_logger = BasicLogger()
        assert hasattr(basic_logger, "level")
        assert hasattr(basic_logger, "appname")
        assert hasattr(basic_logger, "encoding")
        assert hasattr(basic_logger, "datefmt")
        assert hasattr(basic_logger, "timezone")
        assert hasattr(basic_logger, "showlocation")
        assert basic_logger.logger is None

    def test_basic_logger_initialization_with_params(self):
        """Test BasicLogger initialization with custom parameters."""
        basic_logger = BasicLogger(
            level=LogLevel.DEBUG.value,
            name="test_app",
            encoding="utf-8",
            datefmt="%Y-%m-%d %H:%M:%S",
            timezone="UTC",
            showlocation=True,
        )
        assert basic_logger.level == logging.DEBUG
        assert basic_logger.appname == "test_app"
        assert basic_logger.encoding == "utf-8"
        assert basic_logger.datefmt == "%Y-%m-%d %H:%M:%S"
        assert basic_logger.timezone == "UTC"
        assert basic_logger.showlocation is True

    def test_basic_logger_init_method(self):
        """Test BasicLogger init method creates logger."""
        basic_logger = BasicLogger(name="test_init", level=LogLevel.INFO.value)
        logger = basic_logger.init()

        assert isinstance(logger, logging.Logger)
        assert logger.name == "test_init"
        assert logger.level == logging.INFO
        assert hasattr(basic_logger, "logger")
        assert basic_logger.logger is logger

    def test_basic_logger_functionality(self):
        """Test that BasicLogger logger can log messages."""
        basic_logger = BasicLogger(name="test_logging", level=LogLevel.INFO.value)
        logger = basic_logger.init()

        logger.info("Test info message")
        logger.warning("Test warning message")
        logger.error("Test error message")

    def test_basic_logger_level_filtering(self):
        """Test that BasicLogger respects log level filtering."""
        basic_logger = BasicLogger(name="test_level", level=LogLevel.WARNING.value)
        logger = basic_logger.init()

        assert logger.level == logging.WARNING
        assert logger.isEnabledFor(logging.WARNING)
        assert logger.isEnabledFor(logging.ERROR)
        assert not logger.isEnabledFor(logging.INFO)
        assert not logger.isEnabledFor(logging.DEBUG)

    def test_basic_logger_cleanup_static_method(self):
        """Test BasicLogger static cleanup method."""
        basic_logger = BasicLogger(name="test_cleanup", level=LogLevel.INFO.value)
        logger = basic_logger.init()

        handler = logging.StreamHandler()
        logger.addHandler(handler)
        assert len(logger.handlers) > 0

        BasicLogger.cleanup_logger(logger)
        assert len(logger.handlers) == 0

    def test_basic_logger_instance_cleanup_method(self):
        """Test BasicLogger instance cleanup method."""
        basic_logger = BasicLogger(name="test_instance_cleanup", level=LogLevel.INFO.value)
        logger = basic_logger.init()

        handler = logging.StreamHandler()
        logger.addHandler(handler)
        assert len(logger.handlers) > 0

        basic_logger.cleanup_logger(logger)
        assert len(logger.handlers) == 0

    def test_basic_logger_thread_safety(self):
        """Test BasicLogger thread safety with concurrent operations."""
        import threading
        import time

        basic_logger = BasicLogger(name="test_thread_safety", level=LogLevel.INFO.value)
        logger = basic_logger.init()
        results = []

        def log_messages(thread_id):
            try:
                for i in range(10):
                    logger.info(f"Thread {thread_id} message {i}")
                    time.sleep(0.001)
                results.append(f"thread_{thread_id}_success")
            except Exception as e:
                results.append(f"thread_{thread_id}_error_{e}")

        threads = []
        for i in range(5):
            thread = threading.Thread(target=log_messages, args=(i,))
            threads.append(thread)
            thread.start()

        for thread in threads:
            thread.join()

        assert len(results) == 5
        assert all("success" in result for result in results)

    def test_basic_logger_different_log_levels(self):
        """Test BasicLogger with different log levels."""
        log_levels = [
            (LogLevel.DEBUG.value, logging.DEBUG),
            (LogLevel.INFO.value, logging.INFO),
            (LogLevel.WARNING.value, logging.WARNING),
            (LogLevel.ERROR.value, logging.ERROR),
            (LogLevel.CRITICAL.value, logging.CRITICAL),
        ]

        for level_str, level_int in log_levels:
            basic_logger = BasicLogger(name=f"test_{level_str}", level=level_str)
            logger = basic_logger.init()
            assert logger.level == level_int

            BasicLogger.cleanup_logger(logger)

    def test_basic_logger_multiple_instances(self):
        """Test creating multiple BasicLogger instances."""
        loggers = []

        for i in range(5):
            basic_logger = BasicLogger(name=f"test_multi_{i}", level=LogLevel.INFO.value)
            logger = basic_logger.init()
            loggers.append((basic_logger, logger))

            assert logger.name == f"test_multi_{i}"
            assert logger.level == logging.INFO

        for _basic_log, logger in loggers:
            BasicLogger.cleanup_logger(logger)
            assert len(logger.handlers) == 0


class TestBasicLoggerTimezoneIsolation:
    """Test BasicLogger keeps its timezone on its own formatter."""

    @staticmethod
    def _reset(name):
        BasicLogger.cleanup_logger(logging.getLogger(name))

    def test_global_formatter_converter_is_untouched(self):
        original = logging.Formatter.converter
        try:
            BasicLogger(name="tz_isolation_global", timezone="Asia/Tokyo").init()
            assert logging.Formatter.converter is original
        finally:
            logging.Formatter.converter = original
            self._reset("tz_isolation_global")

    def test_loggers_keep_their_own_timezone(self):
        original = logging.Formatter.converter
        try:
            tokyo = BasicLogger(name="tz_isolation_tokyo", datefmt="%H:%M", timezone="Asia/Tokyo").init()
            utc = BasicLogger(name="tz_isolation_utc", datefmt="%H:%M", timezone="UTC").init()
            record = logging.makeLogRecord({"created": 0.0})
            assert tokyo.handlers[0].formatter.formatTime(record, "%H:%M") == "09:00"
            assert utc.handlers[0].formatter.formatTime(record, "%H:%M") == "00:00"
        finally:
            logging.Formatter.converter = original
            self._reset("tz_isolation_tokyo")
            self._reset("tz_isolation_utc")


if __name__ == "__main__":
    pytest.main([__file__])
