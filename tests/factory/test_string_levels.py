import logging
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from pythonlogs import (
    BasicLogger,
    LogLevel,
    RotateWhen,
    SizeLogger,
    TimedLogger,
)
from pythonlogs.core.factory import LoggerFactory, clear_logger_registry
from tests.core.test_log_utils import cleanup_all_loggers, safe_delete_directory


class TestStringLevels:
    """Test string level support across all logger types and methods."""

    @pytest.fixture(autouse=True)
    def setup_temp_dir(self):
        """Set up test fixtures before each test method."""

        cleanup_all_loggers()
        clear_logger_registry()

        self.temp_dir_obj = tempfile.TemporaryDirectory()
        self.temp_dir = self.temp_dir_obj.__enter__()
        self.log_file = "string_test.log"

        yield

        try:
            cleanup_all_loggers()
            clear_logger_registry()

            self.temp_dir_obj.__exit__(None, None, None)
        except OSError:
            try:
                safe_delete_directory(self.temp_dir)
            except Exception:
                print(f"Warning: Could not clean up temporary directory {self.temp_dir}")

    def test_basic_logger_string_levels(self):
        """Test BasicLogger with string levels."""
        test_cases = [
            ("debug", logging.DEBUG),
            ("info", logging.INFO),
            ("warning", logging.WARNING),
            ("error", logging.ERROR),
            ("critical", logging.CRITICAL),
            ("DEBUG", logging.DEBUG),
            ("Info", logging.INFO),
            ("WARNING", logging.WARNING),
            ("Error", logging.ERROR),
            ("CRITICAL", logging.CRITICAL),
        ]

        for level_str, expected_level in test_cases:
            logger = BasicLogger(name=f"test_basic_{level_str}", level=level_str)
            assert logger.level == expected_level

    def test_size_logger_string_levels(self):
        """Test SizeLogger with string levels."""
        test_cases = [
            ("debug", logging.DEBUG),
            ("info", logging.INFO),
            ("warning", logging.WARNING),
            ("error", logging.ERROR),
            ("critical", logging.CRITICAL),
        ]

        for level_str, expected_level in test_cases:
            logger = SizeLogger(
                name=f"test_size_{level_str}",
                level=level_str,
                directory=self.temp_dir,
                filenames=[f"{level_str}.log"],
                maxmbytes=1,
            )
            assert logger.level == expected_level

    def test_timed_logger_string_levels(self):
        """Test TimedLogger with string levels."""
        test_cases = [
            ("debug", logging.DEBUG),
            ("info", logging.INFO),
            ("warning", logging.WARNING),
            ("error", logging.ERROR),
            ("critical", logging.CRITICAL),
        ]

        for level_str, expected_level in test_cases:
            logger = TimedLogger(
                name=f"test_timed_{level_str}",
                level=level_str,
                directory=self.temp_dir,
                filenames=[f"{level_str}.log"],
                when=RotateWhen.HOURLY,
            )
            assert logger.level == expected_level

    def test_factory_create_logger_string_levels(self):
        """Test LoggerFactory.create_logger with string levels."""
        test_cases = [
            ("basic", "debug", logging.DEBUG),
            ("size_rotating", "info", logging.INFO),
            ("timed_rotating", "warning", logging.WARNING),
        ]

        for logger_type_str, level_str, expected_level in test_cases:
            logger = LoggerFactory.create_logger(
                logger_type_str,
                name=f"test_factory_{logger_type_str}_{level_str}",
                level=level_str,
                directory=self.temp_dir if logger_type_str != "basic" else None,
                filenames=[f"{level_str}.log"] if logger_type_str != "basic" else None,
                maxmbytes=1 if logger_type_str == "size_rotating" else None,
                when=RotateWhen.HOURLY if logger_type_str == "timed_rotating" else None,
            )
            assert logger.level == expected_level
            assert isinstance(logger, logging.Logger)

    def test_mixed_enum_and_string_usage(self):
        """Test mixing enum and string usage in the same application."""
        logger_enum = BasicLogger(name="enum_logger", level=LogLevel.DEBUG)

        logger_string = BasicLogger(name="string_logger", level="debug")

        assert logger_enum.level == logger_string.level == logging.DEBUG

    def test_string_level_aliases(self):
        """Test string level aliases (warn, crit)."""
        logger_warn = BasicLogger(name="warn_test", level="warn")
        logger_warning = BasicLogger(name="warning_test", level="warning")
        assert logger_warn.level == logger_warning.level == logging.WARNING

        logger_crit = BasicLogger(name="crit_test", level="crit")
        logger_critical = BasicLogger(name="critical_test", level="critical")
        assert logger_crit.level == logger_critical.level == logging.CRITICAL

    def test_invalid_string_level_fallback(self):
        """Test that invalid string levels fall back to INFO."""
        invalid_levels = ["invalid", "trace", "verbose", "123", ""]

        for invalid_level in invalid_levels:
            logger = BasicLogger(name=f"invalid_{invalid_level or 'empty'}", level=invalid_level)
            assert logger.level == logging.INFO

    def test_string_levels_with_context_managers(self):
        """Test string levels work with context managers."""

        with BasicLogger(name="context_basic", level="warning") as logger:
            assert logger.level == logging.WARNING
            logger.warning("Test warning message")

        with SizeLogger(
            name="context_size",
            level="error",
            directory=self.temp_dir,
            filenames=["context.log"],
            maxmbytes=1,
        ) as logger:
            assert logger.level == logging.ERROR
            logger.error("Test error message")

    def test_factory_registry_with_string_levels(self):
        """Test factory registry works with string levels."""

        logger1 = LoggerFactory.get_or_create_logger("basic", name="registry_test", level="info")
        assert logger1.level == logging.INFO

        logger2 = LoggerFactory.get_or_create_logger("basic", name="registry_test", level="debug")

        assert logger1 is logger2
        assert logger2.level == logging.INFO

    def test_comprehensive_string_level_functionality(self):
        """Test comprehensive functionality with string levels."""
        basic = BasicLogger(name="comp_basic", level="debug")

        size_rotating = SizeLogger(
            name="comp_size",
            level="info",
            directory=self.temp_dir,
            filenames=["comp_size.log"],
            maxmbytes=1,
            streamhandler=True,
        )

        timed_rotating = TimedLogger(
            name="comp_timed",
            level="warning",
            directory=self.temp_dir,
            filenames=["comp_timed.log"],
            when="midnight",
            streamhandler=True,
        )

        basic.debug("Debug message")
        basic.info("Info message")

        size_rotating.info("Size rotating info")
        size_rotating.warning("Size rotating warning")

        timed_rotating.warning("Timed rotating warning")
        timed_rotating.error("Timed rotating error")

        assert basic.level == logging.DEBUG
        assert size_rotating.level == logging.INFO
        assert timed_rotating.level == logging.WARNING


if __name__ == "__main__":
    pytest.main([__file__])
