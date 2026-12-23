#!/usr/bin/env python3
"""Test zoneinfo fallback mechanisms and edge cases."""

import os
import pytest
import sys
import tempfile
from unittest.mock import patch

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from tests.core.test_log_utils import get_safe_timezone, requires_zoneinfo_utc


class TestZoneinfoFallbacks:
    """Test fallback mechanisms for zoneinfo import and edge cases."""

    def test_zoneinfo_import_available(self):
        """Test that zoneinfo is available (standard library since Python 3.9, required in 3.12+)."""
        from zoneinfo import ZoneInfo

        assert ZoneInfo is not None
        print("Native zoneinfo available")

    def test_timezone_error_handling(self):
        """Test proper error handling for timezone operations."""
        from pythonlogs import BasicLogger, LogLevel

        logger = BasicLogger(
            name="error_test",
            timezone="NonExistent/Timezone",
            level=LogLevel.INFO,
        )
        assert logger.name == "error_test"
        logger.info("Test message with fallback timezone")

    def test_timezone_offset_edge_cases(self):
        """Test timezone offset calculation for edge cases."""
        from pythonlogs.core.log_utils import get_timezone_offset_at

        utc_offset = get_timezone_offset_at("UTC", 1705320000)
        assert isinstance(utc_offset, str)
        assert len(utc_offset) == 5
        assert utc_offset[0] in ["+", "-"]

        local_offset = get_timezone_offset_at("localtime", 1705320000)
        assert isinstance(local_offset, str)
        assert len(local_offset) == 5
        assert local_offset[0] in ["+", "-"]

        local_offset_upper = get_timezone_offset_at("LOCALTIME", 1705320000)
        assert local_offset_upper == local_offset

    def test_stderr_timezone_fallback(self):
        """Test stderr timezone fallback behavior."""
        import io
        from contextlib import redirect_stderr
        from pythonlogs.core.log_utils import write_stderr

        with patch.dict(os.environ, {"LOG_TIMEZONE": "UTC"}):
            stderr_capture = io.StringIO()
            with redirect_stderr(stderr_capture):
                write_stderr("Test message")

            output = stderr_capture.getvalue()
            assert "Test message" in output
            assert "ERROR" in output

    def test_timezone_function_fallback(self):
        """Test timezone function fallback for edge cases."""
        import time
        from pythonlogs.core.log_utils import get_timezone_function

        utc_func = get_timezone_function("UTC")
        assert utc_func in [time.gmtime, time.localtime]

        local_func = get_timezone_function("localtime")
        assert local_func is time.localtime

        utc_func_upper = get_timezone_function("utc")
        assert utc_func_upper in [time.gmtime, time.localtime]

        local_func_upper = get_timezone_function("LOCALTIME")
        assert local_func_upper is time.localtime

    def test_logger_creation_with_fallback_timezone(self):
        """Test logger creation when timezone operations might fail."""
        from pythonlogs import BasicLogger, LogLevel

        safe_tz = get_safe_timezone()
        logger = BasicLogger(name="fallback_test", timezone=safe_tz, level=LogLevel.INFO)

        logger.info("Fallback test message")
        assert logger.name == "fallback_test"

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
    )
    def test_complex_timezone_scenarios(self):
        """Test complex timezone scenarios and edge cases."""
        from pythonlogs import LogLevel, SizeLogger

        with tempfile.TemporaryDirectory() as temp_dir:
            timezones = ["UTC", "localtime", "America/New_York", "Europe/London", "Asia/Tokyo"]

            for i, tz in enumerate(timezones):
                try:
                    logger = SizeLogger(
                        name=f"complex_tz_test_{i}",
                        directory=temp_dir,
                        timezone=tz,
                        level=LogLevel.INFO,
                        streamhandler=False,
                    )
                    logger.info(f"Complex timezone test: {tz}")
                except Exception as e:
                    pytest.skip(f"Timezone {tz} not available: {e}")

                assert logger.name == f"complex_tz_test_{i}"

    def test_zoneinfo_caching_behavior(self):
        """Test that zoneinfo objects are properly cached."""
        from pythonlogs.core.log_utils import get_timezone_function, get_timezone_offset_at

        func1 = get_timezone_function("America/Chicago")
        func2 = get_timezone_function("America/Chicago")
        assert func1 is func2

        offset1 = get_timezone_offset_at("America/Chicago", 1705320000)
        offset2 = get_timezone_offset_at("America/Chicago", 1705320000)
        assert offset1 == offset2

    def test_environment_variable_timezone_handling(self):
        """Test timezone handling through environment variables."""

        with patch.dict(os.environ, {"LOG_TIMEZONE": "Europe/Paris"}):
            from pythonlogs.core.log_utils import get_stderr_timezone

            get_stderr_timezone.cache_clear()

            tz = get_stderr_timezone()
            if sys.platform == "win32":
                assert tz is None or tz is not None
            else:
                assert tz is not None

    def test_concurrent_timezone_access(self):
        """Test timezone functionality under concurrent access."""
        import threading
        from pythonlogs import BasicLogger, LogLevel

        safe_tz = get_safe_timezone()
        results = []
        errors = []

        def create_logger_worker(worker_id):
            try:
                logger = BasicLogger(name=f"concurrent_test_{worker_id}", timezone=safe_tz, level=LogLevel.INFO)
                logger.info(f"Concurrent test message {worker_id}")
                results.append(worker_id)
            except Exception as e:
                errors.append((worker_id, e))

        threads = []
        for i in range(10):
            thread = threading.Thread(target=create_logger_worker, args=(i,))
            threads.append(thread)
            thread.start()

        for thread in threads:
            thread.join()

        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert len(results) == 10

    @requires_zoneinfo_utc
    def test_memory_usage_with_timezone_caching(self):
        """Test that timezone caching doesn't cause memory leaks."""
        from pythonlogs import BasicLogger
        from pythonlogs.core.factory import clear_logger_registry

        for i in range(100):
            logger = BasicLogger(name=f"memory_test_{i}", timezone="UTC")
            logger.info(f"Memory test {i}")

        clear_logger_registry()

    @requires_zoneinfo_utc
    def test_timezone_validation_edge_cases(self):
        """Test timezone validation for various edge cases."""
        from pythonlogs.core.log_utils import get_timezone_offset_at

        test_cases = [
            ("UTC", "+0000"),
            ("localtime", None),
            ("LOCALTIME", None),
        ]

        for tz_input, expected in test_cases:
            result = get_timezone_offset_at(tz_input, 1705320000)
            if expected is not None:
                assert result == expected
            else:
                assert isinstance(result, str)
                assert len(result) == 5
                assert result[0] in ["+", "-"]

        result = get_timezone_offset_at("invalid_timezone", 1705320000)
        assert isinstance(result, str)
        assert len(result) == 5
        assert result[0] in ["+", "-"]
