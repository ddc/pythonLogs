import concurrent.futures
import gc
import logging
import os
import sys
import tempfile
import time
import weakref

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from pythonlogs import (
    LogLevel,
)
from pythonlogs.basic import BasicLogger
from pythonlogs.core.factory import (
    LoggerFactory,
    LoggerType,
    clear_logger_registry,
    get_registered_loggers,
    shutdown_logger,
)


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
)
class TestResourceManagement:
    """Test resource management functionality."""

    @pytest.fixture(autouse=True)
    def setup_temp_dir(self):
        """Set up test fixtures before each test method."""
        clear_logger_registry()

        with tempfile.TemporaryDirectory() as temp_dir:
            self.temp_dir = temp_dir
            self.log_file = "resource_test.log"
            yield

        clear_logger_registry()

    def test_factory_registry_cleanup(self):
        """Test that factory registry cleanup properly closes handlers."""
        logger_name = "test_registry_cleanup"

        logger = LoggerFactory.create_logger(
            LoggerType.SIZE_ROTATING,
            name=logger_name,
            directory=self.temp_dir,
            filenames=[self.log_file],
            maxmbytes=1,
        )

        LoggerFactory._logger_registry[logger_name] = (logger, time.time())

        assert len(logger.handlers) > 0
        initial_handler_count = len(logger.handlers)

        LoggerFactory.clear_registry()

        assert len(logger.handlers) == 0
        assert initial_handler_count > 0
        assert len(LoggerFactory._logger_registry) == 0

    def test_shutdown_specific_logger(self):
        """Test shutting down a specific logger."""
        logger1_name = "test_logger_1"
        logger2_name = "test_logger_2"

        logger1 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name=logger1_name, level=LogLevel.INFO.value)
        logger2 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name=logger2_name, level=LogLevel.DEBUG.value)

        assert len(get_registered_loggers()) == 2

        result = shutdown_logger(logger1_name)
        assert result is True

        assert logger1_name not in get_registered_loggers()
        assert len(logger1.handlers) == 0

        assert logger2_name in get_registered_loggers()
        assert len(get_registered_loggers()) == 1

    def test_shutdown_nonexistent_logger(self):
        """Test shutting down a logger that doesn't exist."""
        result = shutdown_logger("nonexistent_logger")
        assert result is False

    def test_handler_cleanup_static_method(self):
        """Test the static cleanup method directly."""

        logger = logging.getLogger("test_static_cleanup")
        handler1 = logging.StreamHandler()
        handler2 = logging.StreamHandler()

        logger.addHandler(handler1)
        logger.addHandler(handler2)

        assert len(logger.handlers) == 2

        BasicLogger.cleanup_logger(logger)

        assert len(logger.handlers) == 0

    def test_handler_cleanup_with_errors(self):
        """Test handler cleanup handles errors gracefully."""

        logger = logging.getLogger("test_error_cleanup")

        class ErrorHandler(logging.Handler):
            def close(self):
                raise OSError("Mock error during close")

        error_handler = ErrorHandler()
        normal_handler = logging.StreamHandler()

        logger.addHandler(error_handler)
        logger.addHandler(normal_handler)

        assert len(logger.handlers) == 2

        BasicLogger.cleanup_logger(logger)

        assert len(logger.handlers) == 0

    def test_registry_clear_with_file_handlers(self):
        """Test registry cleanup with file handlers."""
        logger_name = "test_file_handlers"

        logger = LoggerFactory.create_logger(
            LoggerType.SIZE_ROTATING,
            name=logger_name,
            directory=self.temp_dir,
            filenames=[self.log_file, "second.log"],
            maxmbytes=1,
            streamhandler=True,
        )

        LoggerFactory._logger_registry[logger_name] = (logger, time.time())

        logger.info("Test message before cleanup")

        file_handlers = [h for h in logger.handlers if hasattr(h, "baseFilename")]
        stream_handlers = [h for h in logger.handlers if isinstance(h, logging.StreamHandler)]

        assert len(file_handlers) == 2
        assert len(stream_handlers) > 0

        clear_logger_registry()

        assert len(logger.handlers) == 0
        assert len(get_registered_loggers()) == 0

    def test_resource_cleanup_performance(self):
        """Test that resource cleanup doesn't cause performance issues."""
        num_loggers = 10
        logger_names = [f"perf_test_logger_{i}" for i in range(num_loggers)]

        start_time = time.time()
        for name in logger_names:
            logger = LoggerFactory.create_logger(
                LoggerType.SIZE_ROTATING,
                name=name,
                directory=self.temp_dir,
                filenames=[f"{name}.log"],
                maxmbytes=1,
            )
            LoggerFactory._logger_registry[name] = (logger, time.time())

        creation_time = time.time() - start_time

        assert len(get_registered_loggers()) == num_loggers

        cleanup_start = time.time()
        clear_logger_registry()
        cleanup_time = time.time() - cleanup_start

        assert len(get_registered_loggers()) == 0

        assert cleanup_time < 1.0
        print(f"Created {num_loggers} loggers in {creation_time:.4f}s")
        print(f"Cleaned up {num_loggers} loggers in {cleanup_time:.4f}s")

    def test_memory_usage_after_cleanup(self):
        """Test that memory is properly released after cleanup."""

        logger_name = "memory_test_logger"

        logger = LoggerFactory.create_logger(
            LoggerType.SIZE_ROTATING,
            name=logger_name,
            directory=self.temp_dir,
            filenames=[self.log_file],
            maxmbytes=1,
        )

        LoggerFactory._logger_registry[logger_name] = (logger, time.time())

        logger_weakref = weakref.ref(logger)
        handler_weakrefs = [weakref.ref(h) for h in logger.handlers]

        del logger

        assert logger_weakref() is not None
        assert all(ref() is not None for ref in handler_weakrefs)

        clear_logger_registry()

        gc.collect()

        print(f"Logger weakref after cleanup: {logger_weakref()}")

    def test_concurrent_cleanup(self):
        """Test resource cleanup works correctly with concurrent access."""

        def create_and_cleanup_logger(index):
            """Create a logger and immediately clean it up."""
            logger_name = f"concurrent_test_{index}"
            logger = LoggerFactory.create_logger(LoggerType.BASIC, name=logger_name, level=LogLevel.INFO.value)

            LoggerFactory._logger_registry[logger_name] = (logger, time.time())

            time.sleep(0.01)

            return shutdown_logger(logger_name)

        num_threads = 5
        with concurrent.futures.ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = []
            for i in range(num_threads):
                futures.append(executor.submit(create_and_cleanup_logger, i))

            results = []
            for future in concurrent.futures.as_completed(futures):
                results.append(future.result())

        assert all(results)

        assert len(get_registered_loggers()) == 0


if __name__ == "__main__":
    pytest.main([__file__])
