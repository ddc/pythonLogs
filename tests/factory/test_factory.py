#!/usr/bin/env python3
"""Test the factory pattern implementation."""

import os
import pytest
import sys
import tempfile
import time
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pythonlogs import (
    BasicLogger,
    LogLevel,
    RotateWhen,
    SizeLogger,
    TimedLogger,
)
from pythonlogs.core.factory import (
    LoggerFactory,
    LoggerType,
    clear_logger_registry,
    get_registered_loggers,
)


class TestLoggerFactory:
    """Test cases for the LoggerFactory pattern."""

    def setup_method(self):
        """Clear registry before each test."""
        clear_logger_registry()

    def test_basic_logger_creation_via_factory(self):
        """Test basic logger creation using factory."""
        _basic_logger = LoggerFactory.create_logger(LoggerType.BASIC, name="test_basic")
        assert _basic_logger.name == "test_basic"

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_factory_windows.py",
    )
    def test_size_logger_creation(self):
        """Test size rotating logger creation using convenience function."""
        with tempfile.TemporaryDirectory() as temp_dir:
            size_logger = SizeLogger(name="test_size", directory=temp_dir, maxmbytes=5)
            assert size_logger.name == "test_size"

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_factory_windows.py",
    )
    def test_timed_logger_creation(self):
        """Test timed rotating logger creation."""
        with tempfile.TemporaryDirectory() as temp_dir:
            timed_logger = TimedLogger(name="test_timed", directory=temp_dir, when="midnight")
            assert timed_logger.name == "test_timed"

    def test_logger_registry_caching(self):
        """Test logger registry functionality."""
        clear_logger_registry()
        assert len(get_registered_loggers()) == 0

        logger1 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="cached_logger")
        logger2 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="cached_logger")

        assert logger1 is logger2
        assert len(get_registered_loggers()) == 1

    def test_string_based_logger_type_creation(self):
        """Test string-based logger type creation."""
        string_logger = LoggerFactory.create_logger("basic", name="string_test")
        assert string_logger.name == "string_test"

    def test_invalid_logger_type_handling(self):
        """Test error handling for invalid logger types."""
        with pytest.raises(ValueError, match="Invalid logger type"):
            LoggerFactory.create_logger("invalid_type", name="error_test")

    def test_performance_improvement_with_caching(self):
        """Test performance improvements with registry caching."""

        clear_logger_registry()
        start_time = time.time()
        for i in range(20):
            LoggerFactory.create_logger(LoggerType.BASIC, name=f"perf_test_{i}")
        no_cache_time = time.time() - start_time

        clear_logger_registry()
        start_time = time.time()
        for _i in range(20):
            LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="cached_perf_test")
        cached_time = time.time() - start_time

        assert cached_time <= no_cache_time

    def test_convenience_functions(self):
        """Test all convenience functions work correctly."""
        basic_conv = BasicLogger(name="conv_basic")
        assert basic_conv.name == "conv_basic"

    def test_registry_management(self):
        """Test registry management functions."""
        logger1 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="logger1")
        logger2 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="logger2")

        registered = get_registered_loggers()
        assert len(registered) == 2
        assert "logger1" in registered
        assert "logger2" in registered

        clear_logger_registry()
        assert len(get_registered_loggers()) == 0

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_factory_windows.py",
    )
    def test_logger_with_file_output(self):
        """Test logger creation with actual file output."""
        with tempfile.TemporaryDirectory() as temp_dir:
            logger = SizeLogger(name="file_test", directory=temp_dir, filenames=["test.log"], level="INFO")

            logger.info("Test message")
            logger.warning("Test warning")

            assert logger.name == "file_test"
            assert logger.level == 20

    def test_factory_create_logger_with_enums(self):
        """Test factory create_logger with enum parameters."""
        logger = LoggerFactory.create_logger(LoggerType.BASIC, level=LogLevel.DEBUG, name="enum_test")
        assert logger.name == "enum_test"
        assert logger.level == 10

    def test_factory_create_logger_with_strings(self):
        """Test factory create_logger with string parameters."""
        logger = LoggerFactory.create_logger("basic", level="WARNING", name="string_test")
        assert logger.name == "string_test"
        assert logger.level == 30

    def test_factory_create_logger_invalid_type(self):
        """Test factory create_logger with invalid logger type."""
        with pytest.raises(ValueError, match="Invalid logger type"):
            LoggerFactory.create_logger("invalid_type")

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_factory_windows.py",
    )
    def test_factory_create_size_logger(self):
        """Test factory create_size_rotating_logger method."""
        with tempfile.TemporaryDirectory() as temp_dir:
            logger = LoggerFactory.create_logger(
                LoggerType.SIZE_ROTATING,
                name="size_factory_test",
                directory=temp_dir,
                maxmbytes=10,
                level=LogLevel.INFO,
            )
            assert logger.name == "size_factory_test"

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_factory_windows.py",
    )
    def test_factory_create_timed_logger(self):
        """Test factory create_timed_rotating_logger method."""
        with tempfile.TemporaryDirectory() as temp_dir:
            logger = LoggerFactory.create_logger(
                LoggerType.TIMED_ROTATING,
                name="timed_factory_test",
                directory=temp_dir,
                when=RotateWhen.DAILY,
                level="ERROR",
            )
            assert logger.name == "timed_factory_test"

    def test_factory_create_basic_logger(self):
        """Test factory create_basic_logger method."""
        logger = LoggerFactory.create_logger(LoggerType.BASIC, name="basic_factory_test", level=LogLevel.CRITICAL)
        assert logger.name == "basic_factory_test"
        assert logger.level == 50

    def test_factory_shutdown_logger(self):
        """Test factory shutdown_logger functionality."""
        logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="shutdown_test")
        assert "shutdown_test" in get_registered_loggers()

        result = LoggerFactory.shutdown_logger("shutdown_test")
        assert result is True
        assert "shutdown_test" not in get_registered_loggers()

        result = LoggerFactory.shutdown_logger("non_existent")
        assert result is False

    def test_factory_get_or_create_with_default_name(self):
        """Test get_or_create_logger with default name."""
        logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC)
        assert logger.name is not None

    def test_factory_enum_conversion_edge_cases(self):
        """Test enum conversion edge cases in factory."""
        logger = LoggerFactory.create_logger("basic", name="lowercase_test")
        assert logger.name == "lowercase_test"

        logger = LoggerFactory.create_logger("BASIC", name="uppercase_test")
        assert logger.name == "uppercase_test"

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_factory_windows.py",
    )
    def test_convenience_functions_comprehensive(self):
        """Test all convenience functions with various parameters."""
        basic_logger = BasicLogger(name="conv_basic", level="DEBUG")
        assert basic_logger.name == "conv_basic"

        with tempfile.TemporaryDirectory() as temp_dir:
            size_log = SizeLogger(
                name="conv_size",
                directory=temp_dir,
                filenames=["test1.log", "test2.log"],
                maxmbytes=5,
                daystokeep=30,
            )
            assert size_log.name == "conv_size"

            timed_log = TimedLogger(
                name="conv_timed", directory=temp_dir, when="midnight", sufix="%Y%m%d", daystokeep=7
            )
            assert timed_log.name == "conv_timed"

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_factory_windows.py",
    )
    def test_factory_pattern_match_case_coverage(self):
        """Test all pattern match cases in factory create_logger."""
        with tempfile.TemporaryDirectory() as temp_dir:
            basic = LoggerFactory.create_logger(LoggerType.BASIC, name="match_basic")
            assert basic.name == "match_basic"

            size = LoggerFactory.create_logger(LoggerType.SIZE_ROTATING, name="match_size", directory=temp_dir)
            assert size.name == "match_size"

            timed = LoggerFactory.create_logger(LoggerType.TIMED_ROTATING, name="match_timed", directory=temp_dir)
            assert timed.name == "match_timed"

    def test_factory_registry_copy_safety(self):
        """Test that get_registered_loggers returns a copy."""
        logger1 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="copy_test1")
        logger2 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="copy_test2")

        registry_copy = get_registered_loggers()
        assert len(registry_copy) == 2

        registry_copy["new_logger"] = logger1

        original_registry = get_registered_loggers()
        assert len(original_registry) == 2
        assert "new_logger" not in original_registry

    def test_factory_error_handling_during_cleanup(self):
        """Test error handling during logger cleanup."""

        logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="cleanup_error_test")

        mock_handler = Mock()
        mock_handler.close.side_effect = OSError("Test error")
        logger.addHandler(mock_handler)

        result = LoggerFactory.shutdown_logger("cleanup_error_test")
        assert result is True

    def test_factory_ensure_initialized_behavior(self):
        """Test _ensure_initialized method behavior."""
        LoggerFactory._initialized = False
        LoggerFactory._atexit_registered = False

        logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="init_test")

        assert LoggerFactory._initialized is True
        assert LoggerFactory._atexit_registered is True
        assert logger is not None

        LoggerFactory._ensure_initialized()
        assert LoggerFactory._initialized is True

    @pytest.mark.parametrize("error_type", [OSError, ValueError, RuntimeError])
    def test_factory_atexit_cleanup_error_handling(self, error_type):
        """Test atexit cleanup handles expected exceptions gracefully."""
        with patch.object(LoggerFactory, "clear_registry", side_effect=error_type("Test error")):
            LoggerFactory._atexit_cleanup()

    def test_factory_ttl_cleanup_edge_cases(self):
        """Test TTL cleanup with edge cases."""

        LoggerFactory.set_memory_limits(max_loggers=100, ttl_seconds=1)

        logger1 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="ttl_edge1")
        logger2 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="ttl_edge2")

        assert len(LoggerFactory.get_registered_loggers()) == 2

        time.sleep(1.1)

        logger3 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="ttl_edge3")

        registry = LoggerFactory.get_registered_loggers()
        assert "ttl_edge1" not in registry
        assert "ttl_edge2" not in registry
        assert "ttl_edge3" in registry

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows timing precision issues with LRU eviction - see test_factory_windows.py",
    )
    def test_factory_lru_eviction_comprehensive(self):
        """Test comprehensive LRU eviction scenarios."""
        LoggerFactory.set_memory_limits(max_loggers=2, ttl_seconds=3600)

        logger1 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="lru1")
        logger2 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="lru2")

        logger1_again = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="lru1")
        assert logger1 is logger1_again

        logger3 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="lru3")

        registry = LoggerFactory.get_registered_loggers()
        assert len(registry) == 2
        assert "lru1" in registry
        assert "lru2" not in registry
        assert "lru3" in registry

    def test_factory_memory_limits_from_settings(self):
        """Test memory limits initialization from settings."""

        mock_settings = Mock()
        mock_settings.max_loggers = 50
        mock_settings.logger_ttl_seconds = 1800

        with patch("pythonlogs.core.factory.get_log_settings", return_value=mock_settings):
            LoggerFactory._initialized = False

            LoggerFactory._ensure_initialized()

            assert LoggerFactory._max_loggers == 50
            assert LoggerFactory._logger_ttl == 1800
            assert LoggerFactory._initialized is True

    def test_factory_zero_max_loggers_handling(self):
        """Test handling of zero max_loggers setting."""
        LoggerFactory.set_memory_limits(max_loggers=0, ttl_seconds=3600)

        logger1 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="zero_test1")
        assert logger1 is not None

        registry = LoggerFactory.get_registered_loggers()
        assert len(registry) == 1
        assert "zero_test1" in registry

        logger2 = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="zero_test2")
        assert logger2 is not None
        registry = LoggerFactory.get_registered_loggers()
        assert len(registry) == 1
        assert "zero_test2" in registry
        assert "zero_test1" not in registry

    def test_factory_negative_max_loggers_handling(self):
        """Test handling of negative max_loggers setting."""
        LoggerFactory.set_memory_limits(max_loggers=-1, ttl_seconds=3600)

        logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="negative_test")
        assert logger is not None

        registry = LoggerFactory.get_registered_loggers()
        assert len(registry) == 1
        assert "negative_test" in registry

    def test_factory_large_scale_operations(self):
        """Test factory with large scale operations."""
        LoggerFactory.set_memory_limits(max_loggers=10, ttl_seconds=3600)

        created_loggers = []
        for i in range(20):
            logger = LoggerFactory.get_or_create_logger(LoggerType.BASIC, name=f"scale_test_{i}")
            created_loggers.append(logger)

        registry = LoggerFactory.get_registered_loggers()
        assert len(registry) <= 10

        for logger in created_loggers:
            logger.info("Scale test message")
            assert logger.name is not None

    def test_factory_get_memory_limits(self):
        """Test get_memory_limits returns current settings."""
        LoggerFactory.set_memory_limits(max_loggers=75, ttl_seconds=2400)

        limits = LoggerFactory.get_memory_limits()
        assert limits["max_loggers"] == 75
        assert limits["ttl_seconds"] == 2400

    @pytest.mark.skipif(
        sys.platform == "win32",
        reason="Windows file locking issues with TemporaryDirectory - see test_factory_windows.py",
    )
    def test_timed_logger_context_manager(self):
        """Test TimedLogger context manager __enter__ and __exit__."""
        with tempfile.TemporaryDirectory() as temp_dir:
            with TimedLogger(
                name="context_timed_test",
                directory=temp_dir,
                when="midnight",
                level="INFO",
            ) as logger:
                logger.info("Message inside context manager")
                assert logger.name == "context_timed_test"

    def test_shutdown_logger_convenience_function(self):
        """Test shutdown_logger convenience function."""
        from pythonlogs.core.factory import shutdown_logger

        LoggerFactory.get_or_create_logger(LoggerType.BASIC, name="shutdown_conv_test")
        assert "shutdown_conv_test" in get_registered_loggers()

        result = shutdown_logger("shutdown_conv_test")
        assert result is True
        assert "shutdown_conv_test" not in get_registered_loggers()

        result = shutdown_logger("non_existent_conv")
        assert result is False
