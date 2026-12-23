#!/usr/bin/env python3
"""Test enum usage with the factory pattern."""

import os
import pytest
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pythonlogs import (
    BasicLogger,
    LogLevel,
    RotateWhen,
    TimedLogger,
)
from pythonlogs.core.factory import LoggerFactory, LoggerType, clear_logger_registry


class TestEnumUsage:
    """Test cases for enum usage with factory pattern."""

    def setup_method(self):
        """Clear registry before each test."""
        clear_logger_registry()

    def test_log_level_enum_usage(self):
        """Test LogLevel enum usage."""
        logger = LoggerFactory.create_logger(
            LoggerType.BASIC,
            name="enum_test",
            level=LogLevel.DEBUG,
        )
        assert logger.name == "enum_test"
        assert logger.level == 10

    def test_rotate_when_enum_usage(self):
        """Test RotateWhen enum usage."""
        temp_dir = tempfile.mkdtemp()
        try:
            logger = TimedLogger(
                name="rotate_test",
                directory=temp_dir,
                level=LogLevel.INFO,
                when=RotateWhen.MIDNIGHT,
            )
            assert logger.name == "rotate_test"

        finally:
            clear_logger_registry()
            if sys.platform == "win32":
                import time

                time.sleep(0.1)
            import shutil

            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_mixed_enum_and_string_usage(self):
        """Test mixed enum and string usage."""
        logger = LoggerFactory.create_logger("basic", name="mixed_test", level=LogLevel.WARNING)
        assert logger.name == "mixed_test"
        assert logger.level == 30

    def test_all_log_level_enum_values(self):
        """Test all LogLevel enum values are accessible and work."""
        levels = [
            (LogLevel.DEBUG, 10),
            (LogLevel.INFO, 20),
            (LogLevel.WARNING, 30),
            (LogLevel.ERROR, 40),
            (LogLevel.CRITICAL, 50),
        ]

        for enum_level, expected_int in levels:
            logger = BasicLogger(name=f"test_{enum_level.value.lower()}", level=enum_level)
            assert logger.level == expected_int

    def test_all_rotate_when_enum_values(self):
        """Test all RotateWhen enum values are accessible."""
        when_options = [
            RotateWhen.MIDNIGHT,
            RotateWhen.HOURLY,
            RotateWhen.DAILY,
            RotateWhen.MONDAY,
            RotateWhen.TUESDAY,
            RotateWhen.WEDNESDAY,
            RotateWhen.THURSDAY,
            RotateWhen.FRIDAY,
            RotateWhen.SATURDAY,
            RotateWhen.SUNDAY,
        ]

        expected_values = ["midnight", "H", "D", "W0", "W1", "W2", "W3", "W4", "W5", "W6"]
        actual_values = [when.value for when in when_options]
        assert actual_values == expected_values

    def test_enum_string_conversion(self):
        """Test that enums are properly converted to strings internally."""
        temp_dir = tempfile.mkdtemp()
        try:
            logger = LoggerFactory.create_logger(
                LoggerType.TIMED_ROTATING,
                name="conversion_test",
                directory=temp_dir,
                level=LogLevel.ERROR,
                when=RotateWhen.DAILY,
            )

            assert logger.name == "conversion_test"
            assert logger.level == 40

        finally:
            clear_logger_registry()
            if sys.platform == "win32":
                import time

                time.sleep(0.1)
            import shutil

            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_backward_compatibility_with_strings(self):
        """Test that string values still work alongside enums."""
        temp_dir = tempfile.mkdtemp()
        try:
            logger = TimedLogger(
                name="compat_test",
                directory=temp_dir,
                level="INFO",
                when=RotateWhen.MIDNIGHT,
            )

            assert logger.name == "compat_test"
            assert logger.level == 20

        finally:
            clear_logger_registry()
            if sys.platform == "win32":
                import time

                time.sleep(0.1)
            import shutil

            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_logger_type_enum_values(self):
        """Test LoggerType enum values."""
        types = [LoggerType.BASIC, LoggerType.SIZE_ROTATING, LoggerType.TIMED_ROTATING]
        expected = ["basic", "size_rotating", "timed_rotating"]
        actual = [t.value for t in types]
        assert actual == expected

    def test_case_insensitive_string_logger_types(self):
        """Test that string logger types are case-insensitive."""
        test_cases = ["BASIC", "Basic", "basic", "BASIC"]

        for case in test_cases:
            logger = LoggerFactory.create_logger(case, name=f"case_test_{case}")
            assert logger.name == f"case_test_{case}"

    def test_invalid_enum_conversion(self):
        """Test error handling for invalid enum-like strings."""
        with pytest.raises(ValueError, match="Invalid logger type"):
            LoggerFactory.create_logger("invalid_enum_type", name="error_test")
