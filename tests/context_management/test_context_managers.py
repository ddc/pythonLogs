import logging
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from pythonlogs import (
    LogLevel,
    RotateWhen,
)
from pythonlogs.basic import BasicLogger
from pythonlogs.core.factory import LoggerFactory, clear_logger_registry
from pythonlogs.size import SizeLogger
from pythonlogs.timed import TimedLogger


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="Windows file locking issues with TemporaryDirectory - see equivalent Windows-specific test file",
)
class TestContextManagers:
    """Test context manager functionality for resource management."""

    @pytest.fixture(autouse=True)
    def setup_temp_dir(self):
        """Set up test fixtures before each test method."""
        clear_logger_registry()

        with tempfile.TemporaryDirectory() as temp_dir:
            self.temp_dir = temp_dir
            self.log_file = "test.log"
            yield

        clear_logger_registry()

    def test_basic_logger_context_manager(self):
        """Test BasicLogger as context manager."""
        logger_name = "test_basic_context"

        with BasicLogger(name=logger_name, level=LogLevel.INFO.value) as logger:
            assert isinstance(logger, logging.Logger)
            assert logger.name == logger_name
            assert logger.level == logging.INFO

            logger.info("Test message in context")

        assert len(logger.handlers) == 0

    def test_size_rotating_context_manager(self):
        """Test SizeLogger as context manager."""
        logger_name = "test_size_context"

        with SizeLogger(
            name=logger_name,
            level=LogLevel.DEBUG.value,
            directory=self.temp_dir,
            filenames=[self.log_file],
            maxmbytes=1,
            daystokeep=2,
        ) as logger:
            assert isinstance(logger, logging.Logger)
            assert logger.name == logger_name
            assert logger.level == logging.DEBUG

            file_handlers = [h for h in logger.handlers if hasattr(h, "baseFilename")]
            assert len(file_handlers) > 0

            logger.debug("Test debug message")
            logger.info("Test info message")

        assert len(logger.handlers) == 0

    def test_timed_rotating_context_manager(self):
        """Test TimedLogger as context manager."""
        logger_name = "test_timed_context"

        with TimedLogger(
            name=logger_name,
            level=LogLevel.WARNING.value,
            directory=self.temp_dir,
            filenames=[self.log_file],
            when=RotateWhen.HOURLY.value,
            daystokeep=3,
        ) as logger:
            assert isinstance(logger, logging.Logger)
            assert logger.name == logger_name
            assert logger.level == logging.WARNING

            file_handlers = [h for h in logger.handlers if hasattr(h, "baseFilename")]
            assert len(file_handlers) > 0

            logger.warning("Test warning message")
            logger.error("Test error message")

        assert len(logger.handlers) == 0

    def test_context_manager_exception_handling(self):
        """Test context manager cleanup on exceptions."""
        logger_name = "test_exception_context"
        logger_ref = None

        try:
            with BasicLogger(name=logger_name, level=LogLevel.ERROR.value) as logger:
                logger_ref = logger
                logger.error("Test before exception")
                raise ValueError("Test exception")
        except ValueError:
            pass

        assert logger_ref is not None
        assert len(logger_ref.handlers) == 0

    def test_context_manager_without_init(self):
        """Test context manager calls init() if not already called."""
        logger_instance = BasicLogger(name="test_no_init", level=LogLevel.INFO.value)

        assert logger_instance.logger is None

        with logger_instance as logger:
            assert hasattr(logger_instance, "logger")
            assert logger_instance.logger is not None
            assert isinstance(logger, logging.Logger)
            logger.info("Test message")

        assert len(logger.handlers) == 0

    def test_context_manager_with_existing_init(self):
        """Test context manager with logger already initialized."""
        logger_instance = BasicLogger(name="test_existing_init", level=LogLevel.INFO.value)

        manual_logger = logger_instance.init()
        assert hasattr(logger_instance, "logger")

        with logger_instance as context_logger:
            assert context_logger is manual_logger
            context_logger.info("Test message")

        assert len(manual_logger.handlers) == 0

    def test_multiple_file_handlers_cleanup(self):
        """Test cleanup of multiple file handlers."""
        logger_name = "test_multi_files"
        multiple_files = ["test1.log", "test2.log", "test3.log"]

        with SizeLogger(name=logger_name, directory=self.temp_dir, filenames=multiple_files, maxmbytes=1) as logger:
            file_handlers = [h for h in logger.handlers if hasattr(h, "baseFilename")]
            assert len(file_handlers) == len(multiple_files)

            logger.info("Test message to multiple files")

        assert len(logger.handlers) == 0

    def test_stream_handler_cleanup(self):
        """Test cleanup of stream handlers."""
        logger_name = "test_stream_cleanup"

        with SizeLogger(
            name=logger_name,
            directory=self.temp_dir,
            filenames=[self.log_file],
            streamhandler=True,
        ) as logger:
            stream_handlers = [h for h in logger.handlers if isinstance(h, logging.StreamHandler)]
            file_handlers = [h for h in logger.handlers if hasattr(h, "baseFilename")]

            assert len(stream_handlers) > 0
            assert len(file_handlers) > 0

            logger.info("Test message to file and console")

        assert len(logger.handlers) == 0

    def test_nested_context_managers(self):
        """Test nested context managers don't interfere."""
        with BasicLogger(name="outer_logger", level=LogLevel.INFO.value) as outer_logger:
            outer_logger.info("Outer logger message")

            with BasicLogger(name="inner_logger", level=LogLevel.DEBUG.value) as inner_logger:
                inner_logger.debug("Inner logger message")
                assert outer_logger.name != inner_logger.name

            assert len(inner_logger.handlers) == 0

            outer_logger.info("Outer logger still working")

        assert len(outer_logger.handlers) == 0
        assert len(inner_logger.handlers) == 0

    def test_shutdown_logger(self):
        """Test shutdown_logger functionality."""
        logger_name = "test_shutdown_logger"

        logger = LoggerFactory.get_or_create_logger("basic", name=logger_name, level=LogLevel.INFO.value)

        assert logger_name in LoggerFactory._logger_registry

        handler = logging.StreamHandler()
        logger.addHandler(handler)

        assert len(logger.handlers) > 0

        LoggerFactory.shutdown_logger(logger_name)

        assert len(logger.handlers) == 0

        assert logger_name not in LoggerFactory._logger_registry


if __name__ == "__main__":
    pytest.main([__file__])
