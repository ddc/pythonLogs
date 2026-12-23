#!/usr/bin/env python3
"""Performance tests for zoneinfo vs pytz migration."""

import os
import pytest
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pythonlogs import (
    BasicLogger,
    LogLevel,
    SizeLogger,
)
from pythonlogs.core.factory import clear_logger_registry


@pytest.mark.skipif(os.getenv("CI") == "true", reason="Performance tests unstable in CI")
class TestZoneinfoPerformance:
    """Performance tests for zoneinfo timezone operations."""

    def setup_method(self):
        """Clear registry and caches before each test."""
        clear_logger_registry()

        from pythonlogs.core.log_utils import _get_zone_offset, get_stderr_timezone, get_timezone_function

        get_timezone_function.cache_clear()
        _get_zone_offset.cache_clear()
        get_stderr_timezone.cache_clear()

    def test_timezone_function_caching_performance(self):
        """Test that timezone function caching improves performance."""
        from pythonlogs.core.log_utils import get_timezone_function

        start_time = time.time()
        get_timezone_function("America/New_York")
        first_call_time = time.time() - start_time

        start_time = time.time()
        for _ in range(50):
            get_timezone_function("America/New_York")
        cached_call_time = time.time() - start_time

        cached_avg_time = cached_call_time / 50
        assert cached_avg_time <= first_call_time

    def test_timezone_offset_caching_performance(self):
        """Test timezone offset calculation caching performance."""
        from pythonlogs.core.log_utils import get_timezone_offset_at

        start_time = time.time()
        for _ in range(100):
            get_timezone_offset_at("UTC", 1705320000)
        cached_time = time.time() - start_time

        assert cached_time < 0.1

    def test_logger_creation_performance_with_timezones(self):
        """Test logger creation performance with various timezones."""
        timezones = ["UTC", "localtime", "America/Chicago", "Europe/London"]

        start_time = time.time()

        loggers = []
        for i in range(40):
            tz = timezones[i % len(timezones)]
            logger = BasicLogger(name=f"perf_test_{i}", timezone=tz, level=LogLevel.INFO)
            loggers.append(logger)

        elapsed_time = time.time() - start_time

        assert elapsed_time < 1.0
        assert len(loggers) == 40

    def test_concurrent_timezone_performance(self):
        """Test timezone performance under concurrent access."""
        import threading

        results = []

        def timezone_worker(worker_id):
            start_time = time.time()

            for i in range(10):
                logger = BasicLogger(name=f"concurrent_{worker_id}_{i}", timezone="UTC")
                logger.info(f"Concurrent test {worker_id}-{i}")

            elapsed = time.time() - start_time
            results.append(elapsed)

        threads = []
        for i in range(5):
            thread = threading.Thread(target=timezone_worker, args=(i,))
            threads.append(thread)
            thread.start()

        for thread in threads:
            thread.join()

        assert len(results) == 5
        for elapsed in results:
            assert elapsed < 0.5

    def test_timezone_memory_efficiency(self):
        """Test memory efficiency of timezone caching."""
        try:
            import os
            import psutil

            process = psutil.Process(os.getpid())
            initial_memory = process.memory_info().rss

            loggers = []
            for i in range(200):
                logger = BasicLogger(name=f"memory_test_{i}", timezone="America/New_York")
                loggers.append(logger)

            after_creation_memory = process.memory_info().rss

            loggers.clear()
            clear_logger_registry()

            memory_increase = after_creation_memory - initial_memory

            assert memory_increase < 50 * 1024 * 1024

        except ImportError:
            loggers = []
            for i in range(200):
                logger = BasicLogger(name=f"memory_test_{i}", timezone="America/New_York")
                loggers.append(logger)

            assert len(loggers) == 200

            loggers.clear()
            clear_logger_registry()

    def test_timezone_function_performance_comparison(self):
        """Compare performance of different timezone function types."""
        from pythonlogs.core.log_utils import get_timezone_function

        start_time = time.time()
        for _ in range(1000):
            func = get_timezone_function("UTC")
            func(1705320000)
        utc_time = time.time() - start_time

        start_time = time.time()
        for _ in range(1000):
            func = get_timezone_function("localtime")
            func(1705320000)
        local_time = time.time() - start_time

        start_time = time.time()
        for _ in range(1000):
            func = get_timezone_function("America/Chicago")
            func(1705320000)
        named_time = time.time() - start_time

        assert utc_time < 0.1
        assert local_time < 0.1
        assert named_time < 1.0

    def test_bulk_logger_creation_performance(self):
        """Test performance when creating many loggers with timezones."""
        start_time = time.time()

        timezones = ["UTC", "localtime", "America/New_York", "Europe/Paris", "Asia/Tokyo"]

        for i in range(100):
            tz = timezones[i % len(timezones)]
            logger = BasicLogger(name=f"bulk_test_{i}", timezone=tz)
            logger.info(f"Bulk test message {i}")

        elapsed_time = time.time() - start_time

        assert elapsed_time < 2.0

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
    )
    def test_file_logger_timezone_performance(self):
        """Test performance of file-based loggers with timezones."""
        with tempfile.TemporaryDirectory() as temp_dir:
            start_time = time.time()

            for i in range(20):
                logger = SizeLogger(
                    name=f"file_tz_test_{i}",
                    directory=temp_dir,
                    timezone="America/Chicago",
                    level=LogLevel.INFO,
                    streamhandler=False,
                )

                for j in range(5):
                    logger.info(f"File timezone test {i}-{j}")

            elapsed_time = time.time() - start_time

            assert elapsed_time < 1.5

    @pytest.mark.slow
    def test_stress_test_timezone_operations(self):
        """Stress test timezone operations for performance and stability."""
        import random
        import threading

        timezones = [
            "UTC",
            "localtime",
            "America/New_York",
            "America/Chicago",
            "America/Los_Angeles",
            "Europe/London",
            "Europe/Paris",
            "Europe/Berlin",
            "Asia/Tokyo",
            "Asia/Shanghai",
            "Australia/Sydney",
        ]

        errors = []

        def stress_worker(worker_id):
            try:
                for __i in range(50):
                    tz = random.choice(timezones)

                    logger = BasicLogger(name=f"stress_{worker_id}_{__i}", timezone=tz, level=LogLevel.INFO)
                    logger.info(f"Stress test message {worker_id}-{__i} with {tz}")

                    time.sleep(0.001)

            except Exception as e:
                errors.append((worker_id, e))

        start_time = time.time()

        threads = []
        for _i in range(10):
            thread = threading.Thread(target=stress_worker, args=(_i,))
            threads.append(thread)
            thread.start()

        for thread in threads:
            thread.join()

        elapsed_time = time.time() - start_time

        assert len(errors) == 0, f"Errors during stress test: {errors}"

        assert elapsed_time < 30.0
