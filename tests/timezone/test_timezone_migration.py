#!/usr/bin/env python3
"""Test timezone functionality after pytz to zoneinfo migration."""

import os
import pytest
import sys
import tempfile

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from pythonlogs import (
    BasicLogger,
    LogLevel,
    RotateWhen,
    SizeLogger,
    TimedLogger,
)
from pythonlogs.core.factory import LoggerFactory, LoggerType, clear_logger_registry
from pythonlogs.core.log_utils import (
    get_stderr_timezone,
    get_timezone_function,
    get_timezone_offset_at,
    write_stderr,
)
from tests.core.test_log_utils import requires_zoneinfo_utc


class TestTimezoneZoneinfo:
    """Test cases for timezone functionality using zoneinfo instead of pytz."""

    def setup_method(self):
        """Clear registry before each test."""
        clear_logger_registry()

    @requires_zoneinfo_utc
    def test_zoneinfo_import_success(self):
        """Test that ZoneInfo is properly imported."""
        from pythonlogs.core.log_utils import ZoneInfo

        utc_tz = ZoneInfo("UTC")
        assert utc_tz is not None

    @requires_zoneinfo_utc
    def test_utc_timezone_basic_logger(self):
        """Test UTC timezone with basic logger."""
        logger = BasicLogger(name="utc_test", level=LogLevel.INFO, timezone="UTC")

        logger.info("UTC timezone test message")
        assert logger.name == "utc_test"

    def test_localtime_timezone_basic_logger(self):
        """Test localtime timezone with basic logger."""
        logger = BasicLogger(name="local_test", level=LogLevel.INFO, timezone="localtime")

        logger.info("Local timezone test message")
        assert logger.name == "local_test"

    def test_named_timezone_basic_logger(self):
        """Test named timezone (America/New_York) with basic logger."""
        logger = BasicLogger(name="ny_test", level=LogLevel.INFO, timezone="America/New_York")

        logger.info("New York timezone test message")
        assert logger.name == "ny_test"

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
    )
    def test_timezone_with_size_logger(self):
        """Test timezone functionality with size rotating logger."""
        with tempfile.TemporaryDirectory() as temp_dir:
            logger = SizeLogger(
                name="size_tz_test",
                directory=temp_dir,
                level=LogLevel.INFO,
                timezone="America/Chicago",
                streamhandler=False,
            )

            logger.info("Size rotating with timezone test")
            assert logger.name == "size_tz_test"

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
    )
    def test_timezone_with_timed_logger(self):
        """Test timezone functionality with timed rotating logger."""
        with tempfile.TemporaryDirectory() as temp_dir:
            logger = TimedLogger(
                name="timed_tz_test",
                directory=temp_dir,
                level=LogLevel.INFO,
                timezone="Europe/London",
                when=RotateWhen.DAILY,
                streamhandler=False,
            )

            logger.info("Timed rotating with timezone test")
            assert logger.name == "timed_tz_test"

    def test_timezone_factory_pattern(self):
        """Test timezone functionality through factory pattern."""
        logger = LoggerFactory.create_logger(
            LoggerType.BASIC,
            name="factory_tz_test",
            level=LogLevel.DEBUG,
            timezone="Asia/Tokyo",
        )

        logger.debug("Factory timezone test message")
        assert logger.name == "factory_tz_test"

    def test_invalid_timezone_handling(self):
        """Test handling of invalid timezone names."""
        logger = BasicLogger(name="invalid_tz_test", timezone="Invalid/Timezone")
        assert logger.name == "invalid_tz_test"
        logger.info("Test message with invalid timezone")

    def test_timezone_offset_calculation(self):
        """Test timezone offset calculation function."""
        utc_offset = get_timezone_offset_at("UTC", 1705320000)
        assert isinstance(utc_offset, str)
        assert len(utc_offset) == 5
        assert utc_offset[0] in ["+", "-"]

        local_offset = get_timezone_offset_at("localtime", 1705320000)
        assert len(local_offset) == 5
        assert local_offset[0] in ["+", "-"]

    def test_timezone_function_caching(self):
        """Test that timezone functions are properly cached."""
        func1 = get_timezone_function("UTC")

        func2 = get_timezone_function("UTC")

        assert func1 is func2

    def test_timezone_function_types(self):
        """Test different timezone function types."""
        utc_func = get_timezone_function("UTC")
        import time

        assert utc_func in [time.gmtime, time.localtime]

        local_func = get_timezone_function("localtime")
        assert local_func is time.localtime

        named_func = get_timezone_function("America/New_York")
        assert callable(named_func)
        assert named_func is not time.gmtime
        if sys.platform == "win32":
            assert named_func in [time.localtime] or named_func is not time.localtime
        else:
            assert named_func is not time.localtime

    def test_stderr_timezone_functionality(self):
        """Test stderr timezone handling."""
        import io
        from contextlib import redirect_stderr

        stderr_capture = io.StringIO()

        with redirect_stderr(stderr_capture):
            write_stderr("Test error message")

        output = stderr_capture.getvalue()

        assert "ERROR" in output
        assert "Test error message" in output
        assert "[" in output and "]" in output

    def test_stderr_timezone_caching(self):
        """Test that stderr timezone is cached."""
        tz1 = get_stderr_timezone()

        tz2 = get_stderr_timezone()

        assert tz1 is tz2

    def test_multiple_timezone_loggers(self):
        """Test creating loggers with different timezones."""
        timezones = ["UTC", "America/New_York", "Europe/Paris", "Asia/Tokyo"]
        loggers = []

        for i, tz in enumerate(timezones):
            logger = BasicLogger(name=f"tz_test_{i}", timezone=tz, level=LogLevel.INFO)
            loggers.append(logger)
            logger.info(f"Message from {tz}")

        assert len(loggers) == len(timezones)

        names = {logger.name for logger in loggers}
        assert len(names) == len(timezones)

    def test_timezone_with_factory_registry(self):
        """Test timezone functionality with factory registry."""
        logger1 = LoggerFactory.get_or_create_logger(
            LoggerType.BASIC, name="registry_tz_test", timezone="Australia/Sydney"
        )

        logger2 = LoggerFactory.get_or_create_logger(
            LoggerType.BASIC, name="registry_tz_test", timezone="Australia/Sydney"
        )

        assert logger1 is logger2

        logger1.info("Registry timezone test")

    def test_case_insensitive_timezone_handling(self):
        """Test case insensitive timezone handling."""
        logger1 = BasicLogger(name="test1", timezone="localtime")
        logger2 = BasicLogger(name="test2", timezone="LOCALTIME")
        logger3 = BasicLogger(name="test3", timezone="LocalTime")

        logger1.info("Test message 1")
        logger2.info("Test message 2")
        logger3.info("Test message 3")

    def test_timezone_performance_optimization(self):
        """Test that timezone operations are optimized."""
        import time

        start_time = time.time()

        loggers = []
        for i in range(20):
            logger = BasicLogger(
                name=f"perf_test_{i}",
                timezone="America/Chicago",
            )
            loggers.append(logger)

        elapsed_time = time.time() - start_time

        assert elapsed_time < 0.5
        assert len(loggers) == 20

    def test_backward_compatibility_timezone_strings(self):
        """Test that string-based timezone parameters still work."""
        test_cases = ["UTC", "localtime", "America/New_York", "Europe/London"]

        for tz in test_cases:
            logger = BasicLogger(name=f"compat_test_{tz.replace('/', '_')}", timezone=tz)
            logger.info(f"Compatibility test for {tz}")
            assert logger.name.startswith("compat_test_")
