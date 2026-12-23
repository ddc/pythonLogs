#!/usr/bin/env python3
"""Windows-specific tests for the factory pattern implementation."""

import os
import pytest
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pythonlogs import (
    BasicLogger,
    LogLevel,
    RotateWhen,
    SizeLogger,
    TimedLogger,
)
from pythonlogs.core.factory import LoggerFactory, LoggerType, clear_logger_registry
from tests.core.test_log_utils import (
    cleanup_all_loggers,
    windows_safe_temp_directory,
)


class TestLoggerFactoryWindows:
    """Windows-specific test cases for the LoggerFactory pattern."""

    def setup_method(self):
        """Clear registry before each test."""
        cleanup_all_loggers()
        clear_logger_registry()

    def teardown_method(self):
        """Clean up after each test."""
        cleanup_all_loggers()
        clear_logger_registry()

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_size_logger_creation_windows(self):
        """Test size rotating logger creation using convenience function on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            size_logger = SizeLogger(name="test_size_win", directory=temp_dir, maxmbytes=5)
            assert size_logger.name == "test_size_win"

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_timed_logger_creation_windows(self):
        """Test timed rotating logger creation on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            timed_logger = TimedLogger(name="test_timed_win", directory=temp_dir, when="midnight")
            assert timed_logger.name == "test_timed_win"

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_logger_with_file_output_windows(self):
        """Test logger creation with actual file output on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            logger = SizeLogger(name="file_test_win", directory=temp_dir, filenames=["test.log"], level="INFO")

            logger.info("Test message")
            logger.warning("Test warning")

            assert logger.name == "file_test_win"
            assert logger.level == 20

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_factory_create_size_logger_windows(self):
        """Test factory create_size_rotating_logger method on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            logger = LoggerFactory.create_logger(
                LoggerType.SIZE_ROTATING,
                name="size_factory_test_win",
                directory=temp_dir,
                maxmbytes=10,
                level=LogLevel.INFO,
            )
            assert logger.name == "size_factory_test_win"

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_factory_create_timed_logger_windows(self):
        """Test factory create_timed_rotating_logger method on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            logger = LoggerFactory.create_logger(
                LoggerType.TIMED_ROTATING,
                name="timed_factory_test_win",
                directory=temp_dir,
                when=RotateWhen.DAILY,
                level="ERROR",
            )
            assert logger.name == "timed_factory_test_win"

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_convenience_functions_comprehensive_windows(self):
        """Test all convenience functions with various parameters on Windows."""
        basic_logger = BasicLogger(name="conv_basic_win", level="DEBUG")
        assert basic_logger.name == "conv_basic_win"

        with windows_safe_temp_directory() as temp_dir:
            size_log = SizeLogger(
                name="conv_size_win",
                directory=temp_dir,
                filenames=["test1.log", "test2.log"],
                maxmbytes=5,
                daystokeep=30,
            )
            assert size_log.name == "conv_size_win"

            timed_log = TimedLogger(
                name="conv_timed_win",
                directory=temp_dir,
                when="midnight",
                sufix="%Y%m%d",
                daystokeep=7,
            )
            assert timed_log.name == "conv_timed_win"

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_factory_pattern_match_case_coverage_windows(self):
        """Test all pattern match cases in factory create_logger on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            basic = LoggerFactory.create_logger(LoggerType.BASIC, name="match_basic_win")
            assert basic.name == "match_basic_win"

            size = LoggerFactory.create_logger(LoggerType.SIZE_ROTATING, name="match_size_win", directory=temp_dir)
            assert size.name == "match_size_win"

            timed = LoggerFactory.create_logger(LoggerType.TIMED_ROTATING, name="match_timed_win", directory=temp_dir)
            assert timed.name == "match_timed_win"

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_file_based_size_logger_windows(self):
        """Test file-based size rotating logger example on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            logger = SizeLogger(
                name="app_logger_win",
                directory=temp_dir,
                filenames=["app.log", "debug.log"],
                maxmbytes=1,
                daystokeep=7,
                level=LogLevel.DEBUG,
                streamhandler=False,
            )

            for i in range(10):
                logger.info(f"Log message {i}")
                logger.error(f"Error message {i}")

            assert logger.name == "app_logger_win"

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_time_based_rotating_logger_windows(self):
        """Test time-based rotating logger example on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            logger = TimedLogger(
                name="scheduled_app_win",
                directory=temp_dir,
                filenames=["scheduled.log"],
                when=RotateWhen.DAILY,
                level=LogLevel.WARNING,
                streamhandler=False,
            )

            logger.warning("Scheduled task started")
            logger.error("Task encountered an error")
            logger.critical("Critical system failure")

            assert logger.name == "scheduled_app_win"

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_production_like_multi_logger_setup_windows(self):
        """Test production-like setup with multiple loggers on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            app_logger = LoggerFactory.create_logger(
                LoggerType.SIZE_ROTATING,
                name="production_app_win",
                directory=temp_dir,
                filenames=["app.log"],
                maxmbytes=50,
                daystokeep=30,
                level=LogLevel.INFO,
                streamhandler=False,
                showlocation=True,
                timezone="UTC",
            )

            error_logger = LoggerFactory.create_logger(
                LoggerType.SIZE_ROTATING,
                name="production_errors_win",
                directory=temp_dir,
                filenames=["errors.log"],
                maxmbytes=10,
                daystokeep=90,
                level=LogLevel.ERROR,
                streamhandler=False,
            )

            audit_logger = LoggerFactory.create_logger(
                LoggerType.TIMED_ROTATING,
                name="audit_log_win",
                directory=temp_dir,
                filenames=["audit.log"],
                when=RotateWhen.MIDNIGHT,
                level=LogLevel.INFO,
                streamhandler=False,
            )

            app_logger.info("Application started successfully")
            error_logger.error("Database connection failed")
            audit_logger.info("User login: admin")

            assert app_logger.name != error_logger.name != audit_logger.name

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_logger_registry_in_production_scenario_windows(self):
        """Test logger registry usage in production scenario on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            module1_logger = LoggerFactory.get_or_create_logger(
                LoggerType.SIZE_ROTATING,
                name="shared_app_logger_win",
                directory=temp_dir,
                level=LogLevel.INFO,
            )

            module2_logger = LoggerFactory.get_or_create_logger(
                LoggerType.SIZE_ROTATING,
                name="shared_app_logger_win",
                directory=temp_dir,
            )

            assert module1_logger is module2_logger

            module1_logger.info("Message from module 1")
            module2_logger.info("Message from module 2")

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_mixed_enum_string_usage_example_windows(self):
        """Test realistic mixed usage of enums and strings on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            config_level = "INFO"
            config_when = "midnight"

            logger = TimedLogger(
                name="config_driven_app_win",
                directory=temp_dir,
                level=config_level,
                when=RotateWhen.MIDNIGHT,
                streamhandler=True,
            )

            logger.info("Configuration loaded successfully")
            assert logger.name == "config_driven_app_win"

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_logger_customization_example_windows(self):
        """Test logger with extensive customization on Windows."""
        with windows_safe_temp_directory() as temp_dir:
            logger = LoggerFactory.create_logger(
                LoggerType.TIMED_ROTATING,
                name="custom_app_win",
                directory=temp_dir,
                filenames=["custom.log", "custom_debug.log"],
                level=LogLevel.DEBUG,
                when=RotateWhen.HOURLY,
                daystokeep=14,
                encoding="utf-8",
                datefmt="%Y-%m-%d %H:%M:%S",
                timezone="UTC",
                streamhandler=True,
                showlocation=True,
            )

            logger.debug("Debug information")
            logger.info("Informational message")
            logger.warning("Warning message")
            logger.error("Error occurred")
            logger.critical("Critical failure")

            assert logger.name == "custom_app_win"
            assert logger.level == 10

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_convenience_functions_examples_windows(self):
        """Test all convenience functions with realistic scenarios on Windows."""
        console_logger = BasicLogger(name="console_win", level=LogLevel.WARNING)
        console_logger.warning("Console warning message")

        with windows_safe_temp_directory() as temp_dir:
            app_logger = SizeLogger(
                name="application_win",
                directory=temp_dir,
                maxmbytes=5,
                level=LogLevel.INFO,
            )
            app_logger.info("Application log message")

            audit_logger = TimedLogger(
                name="audit_win",
                directory=temp_dir,
                when=RotateWhen.DAILY,
                level=LogLevel.INFO,
            )
            audit_logger.info("Audit log message")

        names = {console_logger.name, app_logger.name, audit_logger.name}
        assert len(names) == 3

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_factory_lru_eviction_comprehensive_windows(self):
        """Test comprehensive LRU eviction scenarios on Windows with timing considerations."""
        import time

        LoggerFactory.set_memory_limits(max_loggers=2, ttl_seconds=3600)

        logger1 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="lru1_win")
        time.sleep(0.01)

        logger2 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="lru2_win")
        time.sleep(0.01)

        logger1_again = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="lru1_win")
        assert logger1 is logger1_again
        time.sleep(0.01)

        logger3 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="lru3_win")

        registry = LoggerFactory.get_registered_loggers()
        assert len(registry) == 2

        assert "lru3_win" in registry

        lru1_present = "lru1_win" in registry
        lru2_present = "lru2_win" in registry
        assert lru1_present != lru2_present

        evicted_logger = "lru2_win" if lru1_present else "lru1_win"
        remaining_logger = "lru1_win" if lru1_present else "lru2_win"

        assert remaining_logger in registry
        assert evicted_logger not in registry

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_file_locking_resilience_factory(self):
        """Test that Windows file locking resilience works with factory-created loggers."""
        with windows_safe_temp_directory() as temp_dir:
            logger1 = LoggerFactory.create_logger(
                LoggerType.SIZE_ROTATING,
                name="resilience_test1_win",
                directory=temp_dir,
                filenames=["resilience1.log"],
                maxmbytes=1,
                level=LogLevel.INFO,
            )

            logger2 = LoggerFactory.create_logger(
                LoggerType.TIMED_ROTATING,
                name="resilience_test2_win",
                directory=temp_dir,
                filenames=["resilience2.log"],
                when=RotateWhen.HOURLY,
                level=LogLevel.INFO,
            )

            for i in range(10):
                logger1.info(f"Size rotating message {i}")
                logger2.info(f"Timed rotating message {i}")

            assert logger1.name == "resilience_test1_win"
            assert logger2.name == "resilience_test2_win"


if __name__ == "__main__":
    pytest.main([__file__])
