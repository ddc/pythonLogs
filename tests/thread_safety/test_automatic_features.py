"""Test that all automatic features work together in logger classes."""

import gc
import pytest
import sys
import tempfile
import threading
import time
from pythonlogs.basic import BasicLogger
from pythonlogs.core.constants import RotateWhen
from pythonlogs.core.memory_utils import get_active_logger_count
from pythonlogs.size import SizeLogger
from pythonlogs.timed import TimedLogger


class TestAutomaticFeatures:
    """Test that all three automatic features work together."""

    def test_basic_logger_all_automatic_features(self):
        """Test BasicLogger with all automatic features working together."""
        initial_logger_count = get_active_logger_count()

        def test_logger_operations():
            with BasicLogger(name="test_all_features_basic") as logger:
                assert logger is not None
                logger.info("Testing all automatic features")

        threads = []
        for _i in range(5):
            thread = threading.Thread(target=test_logger_operations)
            threads.append(thread)
            thread.start()

        for thread in threads:
            thread.join()

        gc.collect()
        time.sleep(0.1)

        final_logger_count = get_active_logger_count()
        assert final_logger_count >= initial_logger_count

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
    )
    def test_size_logger_all_automatic_features(self):
        """Test SizeLogger with all automatic features working together."""
        with tempfile.TemporaryDirectory() as temp_dir:
            initial_logger_count = get_active_logger_count()

            def test_logger_operations():
                size_log = SizeLogger(
                    name="test_all_features_size",
                    directory=temp_dir,
                    filenames=("test.log",),
                    maxmbytes=1,
                )
                with size_log as logger:
                    assert logger is not None
                    logger.info("Testing size rotating with all features")

            threads = []
            for _i in range(3):
                thread = threading.Thread(target=test_logger_operations)
                threads.append(thread)
                thread.start()

            for thread in threads:
                thread.join()

            gc.collect()
            time.sleep(0.1)

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
    )
    def test_timed_logger_all_automatic_features(self):
        """Test TimedLogger with all automatic features working together."""
        with tempfile.TemporaryDirectory() as temp_dir:
            initial_logger_count = get_active_logger_count()

            def test_logger_operations():
                timed_log = TimedLogger(
                    name="test_all_features_timed",
                    directory=temp_dir,
                    filenames=("test.log",),
                    when=RotateWhen.DAILY,
                    daystokeep=1,
                )
                with timed_log as logger:
                    assert logger is not None
                    logger.info("Testing timed rotating with all features")

            threads = []
            for _i in range(3):
                thread = threading.Thread(target=test_logger_operations)
                threads.append(thread)
                thread.start()

            for thread in threads:
                thread.join()

            gc.collect()
            time.sleep(0.1)

    def test_manual_cleanup_still_works(self):
        """Test that manual cleanup methods still work alongside automatic features."""
        basic_logger = BasicLogger(name="test_manual_cleanup")
        logger = basic_logger.init()

        basic_logger.cleanup_logger(logger)
        BasicLogger.cleanup_logger(logger)

    def test_automatic_features_verification(self):
        """Verify all automatic features are properly configured."""
        basic_logger = BasicLogger(name="test_verification")

        logger = basic_logger.init()
        assert logger is not None

        assert hasattr(basic_logger, "__enter__")
        assert hasattr(basic_logger, "__exit__")
        assert hasattr(basic_logger, "cleanup_logger")

        assert hasattr(basic_logger.__class__, "_lock")
        assert hasattr(basic_logger.init, "thread_safe_wrapped")

        BasicLogger.cleanup_logger(logger)

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
    )
    def test_stress_test_all_features(self):
        """Stress test all automatic features working together."""
        with tempfile.TemporaryDirectory() as temp_dir:
            results = []
            errors = []
            results_lock = threading.Lock()

            def stress_worker(worker_id):
                try:
                    if worker_id % 3 == 0:
                        with BasicLogger(name=f"stress_basic_{worker_id}") as logger:
                            logger.info(f"Stress test basic {worker_id}")
                    elif worker_id % 3 == 1:
                        size_log = SizeLogger(
                            name=f"stress_size_{worker_id}",
                            directory=temp_dir,
                            filenames=(f"stress_{worker_id}.log",),
                            maxmbytes=1,
                        )
                        with size_log as logger:
                            logger.info(f"Stress test size {worker_id}")
                    else:
                        timed_log = TimedLogger(
                            name=f"stress_timed_{worker_id}",
                            directory=temp_dir,
                            filenames=(f"stress_{worker_id}.log",),
                            when=RotateWhen.DAILY,
                        )
                        with timed_log as logger:
                            logger.info(f"Stress test timed {worker_id}")

                    with results_lock:
                        results.append(f"Worker {worker_id} completed")

                except Exception as e:
                    with results_lock:
                        errors.append(f"Worker {worker_id}: {e}")

            threads = []
            for i in range(20):
                thread = threading.Thread(target=stress_worker, args=(i,))
                threads.append(thread)
                thread.start()

            for thread in threads:
                thread.join()

            assert len(errors) == 0, f"Stress test errors: {errors}"
            assert len(results) == 20, f"Expected 20 results, got {len(results)}"
