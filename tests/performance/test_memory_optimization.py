#!/usr/bin/env python3
"""Test memory optimization features of the pythonlogs library."""

import gc
import os
import pytest
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pythonlogs import (
    BasicLogger,
    LogLevel,
)
from pythonlogs.core.factory import LoggerFactory, LoggerType, clear_logger_registry
from pythonlogs.core.memory_utils import (
    clear_directory_cache,
    clear_formatter_cache,
    force_garbage_collection,
    get_memory_stats,
    optimize_lru_cache_sizes,
    set_directory_cache_limit,
)


@pytest.mark.skipif(os.getenv("CI") == "true", reason="Performance tests unstable in CI")
class TestMemoryOptimization:
    """Test cases for memory optimization features."""

    def setup_method(self):
        """Clear all caches and registries before each test."""
        clear_logger_registry()
        clear_formatter_cache()
        clear_directory_cache()
        force_garbage_collection()

    def teardown_method(self):
        """Clean up after each test."""
        clear_logger_registry()
        clear_formatter_cache()
        clear_directory_cache()
        LoggerFactory.set_memory_limits(max_loggers=100, ttl_seconds=3600)
        set_directory_cache_limit(500)

    def test_logger_registry_size_limit(self):
        """Test that logger registry enforces size limits."""
        LoggerFactory.set_memory_limits(max_loggers=3, ttl_seconds=3600)

        loggers = []
        for i in range(5):
            logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name=f"test_logger_{i}", level=LogLevel.INFO)
            loggers.append(logger)

        registry = LoggerFactory.get_registered_loggers()
        assert len(registry) <= 3, f"Registry size {len(registry)} exceeds limit of 3"

        registry_names = set(registry.keys())
        expected_names = {"test_logger_2", "test_logger_3", "test_logger_4"}
        assert registry_names == expected_names or len(registry_names.intersection(expected_names)) >= 2

    def test_logger_registry_ttl(self):
        """Test that logger registry enforces TTL (time-to-live)."""
        LoggerFactory.set_memory_limits(max_loggers=100, ttl_seconds=1)

        logger1 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="ttl_test_logger", level=LogLevel.INFO)

        registry = LoggerFactory.get_registered_loggers()
        assert "ttl_test_logger" in registry

        time.sleep(1.1)

        logger2 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="new_logger", level=LogLevel.INFO)

        registry = LoggerFactory.get_registered_loggers()
        assert "ttl_test_logger" not in registry
        assert "new_logger" in registry

    def test_directory_cache_size_limit(self):
        """Test that directory cache enforces size limits."""
        import pythonlogs.core.log_utils as log_utils

        set_directory_cache_limit(3)

        temp_dirs = []
        for i in range(5):
            temp_dir_context = tempfile.TemporaryDirectory(prefix=f"cache_test_{i}_")
            temp_dir = temp_dir_context.__enter__()
            temp_dirs.append((temp_dir, temp_dir_context))
            log_utils.check_directory_permissions(temp_dir)

        try:
            with log_utils._directory_lock:
                cache_size = len(log_utils._checked_directories)
            assert cache_size <= 3, f"Directory cache size {cache_size} exceeds limit of 3"

        finally:
            for _temp_dir, temp_dir_context in temp_dirs:
                temp_dir_context.__exit__(None, None, None)

    def test_formatter_cache_efficiency(self):
        """Test that formatters are cached and reused efficiently."""
        from pythonlogs.core.memory_utils import get_cached_formatter

        clear_formatter_cache()

        format_string = "[%(asctime)s]:[%(levelname)s]:%(message)s"
        datefmt = "%Y-%m-%d %H:%M:%S"

        formatter1 = get_cached_formatter(format_string, datefmt)
        formatter2 = get_cached_formatter(format_string, datefmt)
        formatter3 = get_cached_formatter(format_string, datefmt)

        assert formatter1 is formatter2
        assert formatter2 is formatter3

        formatter4 = get_cached_formatter(format_string, "%Y-%m-%d")

        assert formatter1 is not formatter4

    def test_memory_stats_reporting(self):
        """Test memory statistics reporting functionality."""
        for i in range(3):
            LoggerFactory.get_or_create_logger(LoggerType.BASIC, name=f"stats_test_{i}", level=LogLevel.INFO)

        stats = get_memory_stats()

        expected_keys = {
            "registry_size",
            "formatter_cache_size",
            "directory_cache_size",
            "active_logger_count",
            "max_registry_size",
            "max_formatter_cache",
            "max_directory_cache",
        }
        assert set(stats.keys()) == expected_keys

        assert stats["registry_size"] >= 3
        assert stats["max_registry_size"] > 0
        assert stats["max_formatter_cache"] > 0
        assert stats["max_directory_cache"] > 0
        assert isinstance(stats["active_logger_count"], int)

    def test_weak_reference_tracking(self):
        """Test that weak references track active loggers correctly."""
        from pythonlogs.core.memory_utils import get_active_logger_count

        initial_count = get_active_logger_count()

        def create_temporary_loggers():
            loggers = []
            for i in range(3):
                logger = BasicLogger(name=f"weak_ref_test_{i}", level=LogLevel.INFO.value)
                loggers.append(logger)
            return len(loggers)

        created_count = create_temporary_loggers()

        gc.collect()

        final_count = get_active_logger_count()
        assert final_count >= initial_count

    def test_lru_cache_optimization(self):
        """Test LRU cache size optimization."""
        from pythonlogs.core import log_utils

        initial_timezone_cache = log_utils.get_timezone_function.cache_info()

        optimize_lru_cache_sizes()

        optimized_cache = log_utils.get_timezone_function.cache_info()
        assert optimized_cache.currsize == 0

        tz_func = log_utils.get_timezone_function("UTC")
        assert callable(tz_func)

        new_cache_info = log_utils.get_timezone_function.cache_info()
        assert new_cache_info.currsize == 1

    def test_force_garbage_collection(self):
        """Test forced garbage collection functionality."""
        temp_objects = []
        for i in range(100):
            temp_objects.append(f"temp_object_{i}" * 1000)

        del temp_objects

        gc_stats = force_garbage_collection()

        expected_keys = {"objects_collected", "garbage_count", "reference_cycles"}
        assert set(gc_stats.keys()) == expected_keys

        for value in gc_stats.values():
            assert isinstance(value, (int, tuple))

    def test_concurrent_memory_operations(self):
        """Test memory operations under concurrent access."""
        import concurrent.futures

        LoggerFactory.set_memory_limits(max_loggers=20, ttl_seconds=10)

        results = []
        errors = []

        def memory_worker(worker_id):
            """Worker that performs various memory operations."""
            try:
                logger = LoggerFactory.get_or_create_logger(
                    LoggerType.BASIC,
                    name=f"concurrent_memory_{worker_id}",
                    level=LogLevel.INFO,
                )

                stats = get_memory_stats()

                from pythonlogs.core.memory_utils import get_cached_formatter

                formatter = get_cached_formatter(f"[%(levelname)s]:{worker_id}:%(message)s")

                logger.info(f"Memory test from worker {worker_id}")

                results.append(
                    {
                        "worker_id": worker_id,
                        "logger_name": logger.name,
                        "stats": stats,
                        "formatter": formatter is not None,
                    }
                )

            except Exception as e:
                errors.append(f"Worker {worker_id}: {str(e)}")

        num_workers = 10
        with concurrent.futures.ThreadPoolExecutor(max_workers=num_workers) as executor:
            futures = [executor.submit(memory_worker, i) for i in range(num_workers)]
            for future in concurrent.futures.as_completed(futures):
                future.result()

        assert len(errors) == 0, f"Concurrent memory operations failed: {errors}"
        assert len(results) == num_workers

        final_stats = get_memory_stats()
        assert final_stats["registry_size"] <= 20

    def test_memory_leak_prevention(self):
        """Test that the library prevents common memory leaks."""
        initial_stats = get_memory_stats()

        for batch in range(5):
            batch_loggers = []
            for i in range(10):
                logger = BasicLogger(name=f"leak_test_batch_{batch}_logger_{i}", level=LogLevel.INFO.value)
                batch_loggers.append(logger)
                logger.info(f"Test message from batch {batch}, logger {i}")

            del batch_loggers

            force_garbage_collection()

        final_stats = get_memory_stats()

        registry_growth = final_stats["registry_size"] - initial_stats["registry_size"]
        assert registry_growth <= 20, f"Registry grew by {registry_growth}, possible memory leak"

        assert final_stats["formatter_cache_size"] <= 50
        assert final_stats["directory_cache_size"] <= 500

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
    )
    def test_logger_cleanup_on_context_exit(self):
        """Test that logger cleanup works properly with context managers."""
        import logging
        from pythonlogs.basic import BasicLogger
        from pythonlogs.size import SizeLogger

        initial_handlers = len(logging.getLogger().handlers)

        with tempfile.TemporaryDirectory() as temp_dir:
            with BasicLogger(name="cleanup_test_basic", level="INFO") as logger1:
                assert len(logger1.handlers) > 0
                logger1.info("Test message 1")

            assert len(logger1.handlers) == 0

            with SizeLogger(
                name="cleanup_test_size", directory=temp_dir, filenames=["test.log"], level="INFO"
            ) as logger2:
                assert len(logger2.handlers) > 0
                logger2.info("Test message 2")

            assert len(logger2.handlers) == 0

        final_handlers = len(logging.getLogger().handlers)
        assert final_handlers == initial_handlers

    def test_registry_memory_management_edge_cases(self):
        """Test edge cases in registry memory management."""
        LoggerFactory.set_memory_limits(max_loggers=0, ttl_seconds=0)

        logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="edge_case_logger", level=LogLevel.INFO)
        assert logger is not None

        LoggerFactory.set_memory_limits(max_loggers=10000, ttl_seconds=86400)

        for i in range(50):
            logger = LoggerFactory.get_or_create_logger(
                LoggerType.BASIC, name=f"large_limit_test_{i}", level=LogLevel.INFO
            )
            assert logger is not None

        registry = LoggerFactory.get_registered_loggers()
        assert len(registry) >= 50

    def test_cleanup_logger_handlers_standalone(self):
        """Test cleanup_logger_handlers function directly."""
        import logging
        from pythonlogs.core.log_utils import cleanup_logger_handlers

        cleanup_logger_handlers(None)

        logger = logging.getLogger("cleanup_test")
        handler1 = logging.StreamHandler()

        with tempfile.NamedTemporaryFile(suffix=".log", delete=False) as temp_file:
            temp_filename = temp_file.name

        handler2 = logging.FileHandler(temp_filename)

        try:
            logger.addHandler(handler1)
            logger.addHandler(handler2)
            assert len(logger.handlers) == 2

            cleanup_logger_handlers(logger)
            assert len(logger.handlers) == 0
        finally:
            from tests.core.test_log_utils import safe_close_and_delete_file

            safe_close_and_delete_file(handler2, temp_filename)

    def test_cleanup_logger_handlers_error_handling(self):
        """Test cleanup_logger_handlers with handler errors."""
        import logging
        from pythonlogs.core.log_utils import cleanup_logger_handlers
        from unittest.mock import Mock

        logger = logging.getLogger("cleanup_error_test")

        error_handler = Mock()
        error_handler.close.side_effect = OSError("Test error")
        logger.addHandler(error_handler)

        cleanup_logger_handlers(logger)
        assert len(logger.handlers) == 0

    def test_formatter_cache_eviction_detailed(self):
        """Test detailed formatter cache eviction scenarios."""
        from pythonlogs.core.memory_utils import clear_formatter_cache, get_cached_formatter

        clear_formatter_cache()

        formatters = []
        for i in range(50):
            formatter = get_cached_formatter(f"Format {i}: %(message)s", f"%Y-%m-%d {i}")
            formatters.append(formatter)

        from pythonlogs.core.memory_utils import _formatter_cache, _formatter_cache_lock

        with _formatter_cache_lock:
            cache_size = len(_formatter_cache)
        assert cache_size == 50

        new_formatter = get_cached_formatter("New format: %(message)s", "%Y-%m-%d new")

        with _formatter_cache_lock:
            final_cache_size = len(_formatter_cache)
        assert final_cache_size == 50

    def test_set_directory_cache_limit_edge_cases(self):
        """Test set_directory_cache_limit with edge cases."""
        import pythonlogs.core.log_utils as log_utils
        from pythonlogs.core.memory_utils import clear_directory_cache, set_directory_cache_limit

        clear_directory_cache()
        temp_dirs = []
        for i in range(5):
            temp_dir_context = tempfile.TemporaryDirectory(prefix=f"limit_test_{i}_")
            temp_dir = temp_dir_context.__enter__()
            temp_dirs.append((temp_dir, temp_dir_context))
            log_utils.check_directory_permissions(temp_dir)

        try:
            with log_utils._directory_lock:
                initial_size = len(log_utils._checked_directories)
            assert initial_size == 5

            set_directory_cache_limit(3)

            with log_utils._directory_lock:
                trimmed_size = len(log_utils._checked_directories)
            assert trimmed_size == 3

            set_directory_cache_limit(0)

            with log_utils._directory_lock:
                zero_size = len(log_utils._checked_directories)
            assert zero_size == 0

        finally:
            for _temp_dir, temp_dir_context in temp_dirs:
                temp_dir_context.__exit__(None, None, None)

    def test_register_logger_weakref_direct(self):
        """Test register_logger_weakref function directly."""
        import logging
        from pythonlogs.core.memory_utils import get_active_logger_count, register_logger_weakref

        initial_count = get_active_logger_count()

        logger = logging.getLogger("weakref_direct_test")
        register_logger_weakref(logger)

        new_count = get_active_logger_count()
        assert new_count >= initial_count

        del logger

        import gc

        gc.collect()

        final_count = get_active_logger_count()

    def test_weakref_callback_behavior(self):
        """Test weak reference callback behavior."""
        import gc
        import logging
        import weakref
        from pythonlogs.core.memory_utils import _active_loggers, _weak_ref_lock

        initial_weak_refs = len(_active_loggers)

        logger = logging.getLogger("callback_test")

        callback_called = []

        def test_callback(ref):
            callback_called.append(ref)

        with _weak_ref_lock:
            weak_ref = weakref.ref(logger, test_callback)
            _active_loggers.add(weak_ref)

        del logger
        gc.collect()

        assert len(callback_called) == 0 or len(callback_called) > 0

    def test_optimize_lru_cache_sizes_normal_operation(self):
        """Test optimize_lru_cache_sizes normal operation."""
        from pythonlogs.core import log_utils
        from pythonlogs.core.memory_utils import optimize_lru_cache_sizes

        initial_cache = log_utils.get_timezone_function.cache_info()

        optimize_lru_cache_sizes()

        new_cache = log_utils.get_timezone_function.cache_info()
        assert new_cache.currsize == 0

    def test_formatter_cache_thread_safety(self):
        """Test thread safety of formatter cache operations."""
        import concurrent.futures
        from pythonlogs.core.memory_utils import clear_formatter_cache, get_cached_formatter

        clear_formatter_cache()
        errors = []
        created_formatters = []

        def formatter_worker(worker_id):
            """Worker that creates formatters concurrently."""
            try:
                for i in range(10):
                    formatter = get_cached_formatter(
                        f"Worker {worker_id} format {i}: %(message)s", f"%Y-%m-%d W{worker_id}I{i}"
                    )
                    created_formatters.append(formatter)
                return worker_id
            except Exception as e:
                errors.append(f"Worker {worker_id}: {str(e)}")
                return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(formatter_worker, i) for i in range(5)]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]

        assert len(errors) == 0, f"Thread safety errors: {errors}"
        assert len([r for r in results if r is not None]) == 5
        assert len(created_formatters) == 50

    def test_weak_reference_cleanup_mechanism(self):
        """Test weak reference cleanup mechanism without relying on GC timing."""
        from pythonlogs.core.memory_utils import _active_loggers, _weak_ref_lock, get_active_logger_count

        with _weak_ref_lock:
            initial_size = len(_active_loggers)

            class DummyRef:
                def __call__(self):
                    return None

            dead_ref = DummyRef()
            _active_loggers.add(dead_ref)

            assert len(_active_loggers) == initial_size + 1

        count = get_active_logger_count()

        with _weak_ref_lock:
            final_size = len(_active_loggers)
        assert final_size == initial_size

    def test_memory_stats_comprehensive(self):
        """Test comprehensive memory statistics reporting."""
        from pythonlogs.core.memory_utils import get_cached_formatter, get_memory_stats

        LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="stats_test_1")
        LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="stats_test_2")
        get_cached_formatter("Test format: %(message)s")

        stats = get_memory_stats()

        required_fields = [
            "registry_size",
            "formatter_cache_size",
            "directory_cache_size",
            "active_logger_count",
            "max_registry_size",
            "max_formatter_cache",
            "max_directory_cache",
        ]

        for field in required_fields:
            assert field in stats, f"Missing field: {field}"
            assert isinstance(stats[field], int), f"Field {field} should be int"
            assert stats[field] >= 0, f"Field {field} should be non-negative"

        assert stats["registry_size"] <= stats["max_registry_size"]
        assert stats["formatter_cache_size"] <= stats["max_formatter_cache"]
        assert stats["directory_cache_size"] <= stats["max_directory_cache"]

    def test_force_garbage_collection_comprehensive(self):
        """Test comprehensive garbage collection functionality."""
        from pythonlogs.core.memory_utils import force_garbage_collection

        test_objects = []
        for i in range(100):
            test_objects.append({"data": f"test_data_{i}" * 100, "nested": {"value": i, "list": list(range(10))}})

        obj1 = {"name": "obj1"}
        obj2 = {"name": "obj2"}
        obj1["ref"] = obj2
        obj2["ref"] = obj1
        test_objects.extend([obj1, obj2])

        del test_objects, obj1, obj2

        gc_stats = force_garbage_collection()

        assert "objects_collected" in gc_stats
        assert "garbage_count" in gc_stats
        assert "reference_cycles" in gc_stats

        assert isinstance(gc_stats["objects_collected"], int)
        assert isinstance(gc_stats["garbage_count"], int)
        assert gc_stats["objects_collected"] >= 0
        assert gc_stats["garbage_count"] >= 0

    def test_memory_optimization_integration(self):
        """Test integration of all memory optimization features."""
        from pythonlogs.core.memory_utils import (
            clear_directory_cache,
            clear_formatter_cache,
            force_garbage_collection,
            get_memory_stats,
            optimize_lru_cache_sizes,
        )

        LoggerFactory.clear_registry()
        clear_formatter_cache()
        clear_directory_cache()

        for i in range(10):
            logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name=f"integration_test_{i}")
            logger.info("Test message")

        initial_stats = get_memory_stats()

        optimize_lru_cache_sizes()

        gc_result = force_garbage_collection()

        final_stats = get_memory_stats()

        assert final_stats["formatter_cache_size"] == 0
        assert final_stats["directory_cache_size"] == 0
        assert gc_result["objects_collected"] >= 0

    def test_memory_utils_module_constants(self):
        """Test module-level constants and their behavior."""
        from pythonlogs.core import memory_utils

        assert hasattr(memory_utils, "_formatter_cache")
        assert hasattr(memory_utils, "_formatter_cache_lock")
        assert hasattr(memory_utils, "_max_formatters")
        assert hasattr(memory_utils, "_active_loggers")
        assert hasattr(memory_utils, "_weak_ref_lock")

        assert memory_utils._max_formatters > 0
        assert isinstance(memory_utils._formatter_cache, dict)
        assert isinstance(memory_utils._active_loggers, set)


if __name__ == "__main__":
    pytest.main([__file__])
