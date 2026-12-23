#!/usr/bin/env python3
"""Windows-specific performance tests for the factory pattern and optimizations."""

import os
import pytest
import sys
import time

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from pythonlogs import (
    LogLevel,
    SizeLogger,
)
from pythonlogs.core.factory import (
    LoggerFactory,
    LoggerType,
    clear_logger_registry,
    get_registered_loggers,
)
from tests.core.test_log_utils import windows_safe_temp_directory


@pytest.mark.skipif(os.getenv("CI") == "true", reason="Performance tests unstable in CI")
class TestPerformanceWindows:
    """Windows-specific performance tests for factory pattern and optimizations."""

    def setup_method(self):
        """Clear registry before each test."""
        clear_logger_registry()

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_directory_permission_caching_windows(self):
        """Test that directory permission checking is cached on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            start_time = time.perf_counter()
            logger1 = SizeLogger(name="dir_test_1_win", directory=temp_dir)
            first_call_time = time.perf_counter() - start_time

            start_time = time.perf_counter()
            for i in range(10):
                logger = SizeLogger(
                    name=f"dir_test_{i + 2}_win",
                    directory=temp_dir,
                )
            subsequent_calls_time = time.perf_counter() - start_time

            avg_subsequent_time = subsequent_calls_time / 10

            min_threshold = 0.001
            if first_call_time < min_threshold:
                assert avg_subsequent_time >= 0
            else:
                assert avg_subsequent_time <= first_call_time * 3

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_mixed_logger_types_performance_windows(self):
        """Test performance when creating mixed logger types on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            start_time = time.time()

            loggers = []
            for i in range(30):
                if i % 3 == 0:
                    logger = LoggerFactory.create_logger(LoggerType.BASIC, name=f"mixed_basic_{i}_win")
                elif i % 3 == 1:
                    logger = SizeLogger(name=f"mixed_size_{i}_win", directory=temp_dir)
                else:
                    logger = LoggerFactory.create_logger(
                        LoggerType.TIMED_ROTATING, name=f"mixed_timed_{i}_win", directory=temp_dir
                    )
                loggers.append(logger)

            elapsed_time = time.time() - start_time

            assert elapsed_time < 3.0
            assert len(loggers) == 30

    @pytest.mark.slow
    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_stress_test_factory_pattern_windows(self):
        """Stress test the factory pattern with intensive usage on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            start_time = time.time()

            for i in range(200):
                if i % 4 == 0:
                    logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="stress_cached_win")
                elif i % 4 == 1:
                    logger = LoggerFactory.create_logger("basic", name=f"stress_basic_{i}_win")
                elif i % 4 == 2:
                    logger = SizeLogger(name=f"stress_size_{i}_win", directory=temp_dir, level=LogLevel.WARNING)
                else:
                    logger = LoggerFactory.create_logger(
                        LoggerType.TIMED_ROTATING,
                        name=f"stress_timed_{i}_win",
                        directory=temp_dir,
                        when="midnight",
                    )

                logger.info(f"Stress test message {i}")

            elapsed_time = time.time() - start_time

            assert elapsed_time < 10.0

            assert "stress_cached_win" in get_registered_loggers()

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_enum_vs_string_performance_windows(self):
        """Test that enum usage doesn't significantly impact performance on Windows."""
        start_time = time.perf_counter()
        for i in range(25):
            LoggerFactory.create_logger("basic", name=f"string_test_{i}_win", level="INFO")
        string_time = time.perf_counter() - start_time

        start_time = time.perf_counter()
        for i in range(25):
            LoggerFactory.create_logger(LoggerType.BASIC, name=f"enum_test_{i}_win", level=LogLevel.INFO)
        enum_time = time.perf_counter() - start_time

        min_threshold = 0.001
        if string_time < min_threshold:
            assert enum_time < 0.1
        else:
            assert enum_time <= string_time * 1.6

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_file_locking_resilience_performance(self):
        """Test performance with Windows file locking scenarios."""
        with windows_safe_temp_directory() as temp_dir:
            start_time = time.time()

            loggers = []
            for i in range(20):
                logger = SizeLogger(
                    name=f"file_lock_test_{i}_win",
                    directory=temp_dir,
                    filenames=[f"test_{i}.log"],
                    maxmbytes=1,
                    level=LogLevel.INFO,
                )
                loggers.append(logger)

                for j in range(5):
                    logger.info(f"Test message {j} from logger {i}")

            elapsed_time = time.time() - start_time

            assert elapsed_time < 5.0
            assert len(loggers) == 20


if __name__ == "__main__":
    pytest.main([__file__])
