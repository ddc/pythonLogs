"""Test automatic thread safety implementation."""

import pytest
import sys
import threading
from pythonlogs.basic import BasicLogger
from pythonlogs.core.constants import RotateWhen
from pythonlogs.size import SizeLogger
from pythonlogs.timed import TimedLogger


class TestAutomaticThreadSafety:
    """Test cases for automatic thread safety of logger classes."""

    def test_basic_logger_automatic_thread_safety(self):
        """Test BasicLogger with automatic thread safety decorators."""
        basic_logger = BasicLogger(name="test_auto_thread_safety")
        results = []
        errors = []

        def worker(worker_id):
            try:
                logger = basic_logger.init()
                logger.info(f"Worker {worker_id} logging message")
                basic_logger.cleanup_logger(logger)
                results.append(f"Worker {worker_id} completed")
            except Exception as e:
                errors.append(f"Worker {worker_id}: {e}")

        threads = []
        for i in range(10):
            thread = threading.Thread(target=worker, args=(i,))
            threads.append(thread)
            thread.start()

        for thread in threads:
            thread.join()

        assert len(errors) == 0, f"Automatic thread safety errors: {errors}"
        assert len(results) == 10, f"Expected 10 results, got {len(results)}"

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
    )
    def test_size_logger_automatic_thread_safety(self):
        """Test SizeLogger with automatic thread safety decorators."""
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            log = SizeLogger(
                name="test_auto_size_rotating",
                directory=temp_dir,
                filenames=("test.log",),
                maxmbytes=1,
            )
            results = []
            errors = []

            def worker(worker_id):
                try:
                    logger = log.init()
                    logger.info(f"Size rotating worker {worker_id}")
                    log.cleanup_logger(logger)
                    results.append(f"Worker {worker_id} completed")
                except Exception as e:
                    errors.append(f"Worker {worker_id}: {e}")

            threads = []
            for i in range(5):
                thread = threading.Thread(target=worker, args=(i,))
                threads.append(thread)
                thread.start()

            for thread in threads:
                thread.join()

            assert len(errors) == 0, f"Size rotating automatic thread safety errors: {errors}"
            assert len(results) == 5, f"Expected 5 results, got {len(results)}"

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
    )
    def test_timed_logger_automatic_thread_safety(self):
        """Test TimedLogger with automatic thread safety decorators."""
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            log = TimedLogger(
                name="test_auto_timed_rotating",
                directory=temp_dir,
                filenames=("test.log",),
                when=RotateWhen.DAILY,
                daystokeep=1,
            )
            results = []
            errors = []

            def worker(worker_id):
                try:
                    logger = log.init()
                    logger.info(f"Timed rotating worker {worker_id}")
                    log.cleanup_logger(logger)
                    results.append(f"Worker {worker_id} completed")
                except Exception as e:
                    errors.append(f"Worker {worker_id}: {e}")

            threads = []
            for i in range(5):
                thread = threading.Thread(target=worker, args=(i,))
                threads.append(thread)
                thread.start()

            for thread in threads:
                thread.join()

            assert len(errors) == 0, f"Timed rotating automatic thread safety errors: {errors}"
            assert len(results) == 5, f"Expected 5 results, got {len(results)}"

    def test_automatic_locking_verification(self):
        """Verify that automatic locking is actually working by checking decorator presence."""
        basic_logger = BasicLogger(name="test_lock_verification")

        assert hasattr(basic_logger.__class__, "_lock"), "Class should have automatic lock"
        assert hasattr(basic_logger.init, "thread_safe_wrapped"), "Method should be wrapped for thread safety"

        logger = basic_logger.init()
        assert logger is not None, "Logger should be initialized"
        BasicLogger.cleanup_logger(logger)
