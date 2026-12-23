#!/usr/bin/env python3
"""Performance tests for the factory pattern and optimizations."""

import os
import pytest
import sys
import tempfile
import time

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from pythonlogs import (
    BasicLogger,
    LogLevel,
    SizeLogger,
)
from pythonlogs.core.factory import (
    LoggerFactory,
    LoggerType,
    clear_logger_registry,
    get_registered_loggers,
)
from tests.core.test_log_utils import get_safe_timezone


@pytest.mark.skipif(os.getenv("CI") == "true", reason="Performance tests unstable in CI")
class TestPerformance:
    """Performance tests for factory pattern and optimizations."""

    def setup_method(self):
        """Clear registry before each test."""
        clear_logger_registry()

    def test_settings_caching_performance(self):
        """Test that settings caching improves performance."""
        start_time = time.time()

        loggers = []
        for i in range(50):
            logger = LoggerFactory.create_logger(LoggerType.BASIC, name=f"settings_test_{i}")
            loggers.append(logger)

        elapsed_time = time.time() - start_time

        assert elapsed_time < 1.0
        assert len(loggers) == 50

        names = {logger.name for logger in loggers}
        assert len(names) == 50

    def test_registry_caching_performance(self):
        """Test that registry caching provides significant performance improvement."""
        start_time = time.time()
        for i in range(30):
            LoggerFactory.create_logger(LoggerType.BASIC, name=f"no_cache_{i}")
        no_cache_time = time.time() - start_time

        clear_logger_registry()
        start_time = time.time()
        for _i in range(30):
            LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="cached_logger")
        cache_time = time.time() - start_time

        if no_cache_time > 0:
            performance_improvement = (no_cache_time - cache_time) / no_cache_time
            assert performance_improvement > 0.1
        else:
            assert cache_time <= no_cache_time

        assert len(get_registered_loggers()) == 1

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_performance_windows.py",
    )
    def test_directory_permission_caching(self):
        """Test that directory permission checking is cached."""
        with tempfile.TemporaryDirectory() as temp_dir:
            start_time = time.time()
            logger1 = SizeLogger(name="dir_test_1", directory=temp_dir)
            first_call_time = time.time() - start_time

            start_time = time.time()
            for i in range(10):
                logger = SizeLogger(
                    name=f"dir_test_{i + 2}",
                    directory=temp_dir,
                )
            subsequent_calls_time = time.time() - start_time

            avg_subsequent_time = subsequent_calls_time / 10
            assert avg_subsequent_time <= first_call_time

    def test_timezone_function_caching(self):
        """Test that timezone functions are cached for performance."""
        start_time = time.time()

        safe_tz = get_safe_timezone()
        loggers = []
        for i in range(20):
            logger = BasicLogger(name=f"tz_test_{i}", timezone=safe_tz)
            loggers.append(logger)

        elapsed_time = time.time() - start_time

        assert elapsed_time < 0.5
        assert len(loggers) == 20

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows timing precision issues - see test_performance_windows.py",
    )
    def test_enum_vs_string_performance(self):
        """Test that enum usage doesn't significantly impact performance."""
        start_time = time.time()
        for i in range(25):
            LoggerFactory.create_logger("basic", name=f"string_test_{i}", level="INFO")
        string_time = time.time() - start_time

        start_time = time.time()
        for i in range(25):
            LoggerFactory.create_logger(LoggerType.BASIC, name=f"enum_test_{i}", level=LogLevel.INFO)
        enum_time = time.time() - start_time

        assert enum_time <= string_time * 1.6

    def test_large_scale_logger_creation(self):
        """Test performance with larger number of loggers."""
        start_time = time.time()

        loggers = []
        for i in range(100):
            logger = LoggerFactory.create_logger(LoggerType.BASIC, name=f"scale_test_{i}", level=LogLevel.INFO)
            loggers.append(logger)

        elapsed_time = time.time() - start_time

        assert elapsed_time < 2.0
        assert len(loggers) == 100

        names = {logger.name for logger in loggers}
        assert len(names) == 100

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_performance_windows.py",
    )
    def test_mixed_logger_types_performance(self):
        """Test performance when creating mixed logger types."""
        with tempfile.TemporaryDirectory() as temp_dir:
            start_time = time.time()

            loggers = []
            for i in range(30):
                if i % 3 == 0:
                    logger = LoggerFactory.create_logger(LoggerType.BASIC, name=f"mixed_basic_{i}")
                elif i % 3 == 1:
                    logger = SizeLogger(name=f"mixed_size_{i}", directory=temp_dir)
                else:
                    logger = LoggerFactory.create_logger(
                        LoggerType.TIMED_ROTATING, name=f"mixed_timed_{i}", directory=temp_dir
                    )
                loggers.append(logger)

            elapsed_time = time.time() - start_time

            assert elapsed_time < 1.5
            assert len(loggers) == 30

    def test_memory_usage_with_registry(self):
        """Test that registry doesn't cause excessive memory usage."""
        for i in range(50):
            LoggerFactory.get_or_create_logger(LoggerType.BASIC, name=f"memory_test_{i}")

        registered = get_registered_loggers()
        assert len(registered) == 50

        clear_logger_registry()

        assert len(get_registered_loggers()) == 0

    @pytest.mark.slow
    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_performance_windows.py",
    )
    def test_stress_test_factory_pattern(self):
        """Stress test the factory pattern with intensive usage."""
        with tempfile.TemporaryDirectory() as temp_dir:
            start_time = time.time()

            for i in range(200):
                if i % 4 == 0:
                    logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="stress_cached")
                elif i % 4 == 1:
                    logger = LoggerFactory.create_logger("basic", name=f"stress_basic_{i}")
                elif i % 4 == 2:
                    logger = SizeLogger(name=f"stress_size_{i}", directory=temp_dir, level=LogLevel.WARNING)
                else:
                    logger = LoggerFactory.create_logger(
                        LoggerType.TIMED_ROTATING,
                        name=f"stress_timed_{i}",
                        directory=temp_dir,
                        when="midnight",
                    )

                logger.info(f"Stress test message {i}")

            elapsed_time = time.time() - start_time

            assert elapsed_time < 5.0

            assert "stress_cached" in get_registered_loggers()
