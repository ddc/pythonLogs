#!/usr/bin/env python3
"""Utility functions and tests for log_utils module."""

import contextlib
import functools
import io
import logging
import os
import pytest
import sys
import tempfile
import time
from contextlib import contextmanager

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pythonlogs.core import log_utils


def skip_if_no_zoneinfo_utc():
    """Skip test if UTC timezone data is not available (common on Windows without tzdata)."""
    from zoneinfo import ZoneInfo

    try:
        ZoneInfo("UTC")
    except KeyError:
        pytest.skip("UTC timezone data missing on this system (install tzdata package)")


def get_safe_timezone():
    """Get a timezone that works on all platforms."""
    from zoneinfo import ZoneInfo

    try:
        ZoneInfo("UTC")
        return "UTC"
    except KeyError:
        return "localtime"


def requires_zoneinfo_utc(func):
    """Decorator to skip tests that require zoneinfo UTC support."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        skip_if_no_zoneinfo_utc()
        return func(*args, **kwargs)

    return wrapper


def requires_zoneinfo(timezone):
    """Decorator to skip tests that require a specific timezone."""
    from zoneinfo import ZoneInfo

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                ZoneInfo(timezone)
            except KeyError:
                pytest.skip(f"Timezone '{timezone}' data not available on this system")
            return func(*args, **kwargs)

        return wrapper

    return decorator


def patch_logger_kwargs_with_safe_timezone(kwargs):
    """Patch logger kwargs to use safe timezone if UTC is specified but not available."""
    from zoneinfo import ZoneInfo

    if kwargs.get("timezone") == "UTC":
        try:
            ZoneInfo("UTC")
        except KeyError:
            kwargs["timezone"] = "localtime"
    return kwargs


def safe_delete_file(filepath, max_attempts=3, delay=0.1):
    """Safely delete a file with cross-platform compatibility."""
    if not os.path.exists(filepath):
        return True

    for attempt in range(max_attempts):
        try:
            os.unlink(filepath)
            return True
        except PermissionError:
            if sys.platform == "win32":
                if attempt < max_attempts - 1:
                    time.sleep(delay)
                    continue
                else:
                    print(f"Warning: Could not delete {filepath} after {max_attempts} attempts")
                    return False
            else:
                raise
        except OSError:
            raise

    return False


def safe_close_and_delete_file(file_handler, filepath, max_attempts=3, delay=0.1):
    """Safely close a file handler and delete the associated file."""
    if file_handler is not None:
        try:
            file_handler.close()
        except (OSError, AttributeError):
            pass

    if sys.platform == "win32":
        time.sleep(0.05)

    return safe_delete_file(filepath, max_attempts, delay)


def cleanup_logger_handlers(logger):
    """Safely close and remove all handlers from a logger."""
    if logger is None:
        return

    handlers = logger.handlers.copy()

    for handler in handlers:
        try:
            handler.close()
        except (OSError, AttributeError):
            pass
        finally:
            try:
                logger.removeHandler(handler)
            except (ValueError, AttributeError):
                pass

    if sys.platform == "win32":
        time.sleep(0.05)


def cleanup_all_loggers():
    """Clean up all loggers by closing their handlers."""
    import logging

    loggers_to_cleanup = []

    root_logger = logging.getLogger()
    if root_logger.handlers:
        loggers_to_cleanup.append(root_logger)

    for name in logging.Logger.manager.loggerDict:
        logger = logging.getLogger(name)
        if logger.handlers:
            loggers_to_cleanup.append(logger)

    for logger in loggers_to_cleanup:
        cleanup_logger_handlers(logger)

    if sys.platform == "win32":
        time.sleep(0.1)


def safe_delete_directory(directory_path, max_attempts=5, delay=0.2):
    """Safely delete a directory with Windows compatibility."""
    import shutil

    if not os.path.exists(directory_path):
        return True

    for attempt in range(max_attempts):
        try:
            shutil.rmtree(directory_path)
            return True
        except PermissionError:
            if sys.platform == "win32":
                if attempt < max_attempts - 1:
                    cleanup_all_loggers()
                    time.sleep(delay)
                    continue
                else:
                    print(f"Warning: Could not delete directory {directory_path} after {max_attempts} attempts")
                    return False
            else:
                raise
        except OSError:
            raise

    return False


@contextmanager
def windows_safe_temp_directory(**kwargs):
    """Context manager for creating temporary directories that are safely cleaned up on Windows."""
    cleanup_all_loggers()

    temp_dir_obj = tempfile.TemporaryDirectory(**kwargs)
    temp_dir = temp_dir_obj.__enter__()

    try:
        yield temp_dir
    finally:
        try:
            cleanup_all_loggers()

            temp_dir_obj.__exit__(None, None, None)
        except OSError:
            try:
                safe_delete_directory(temp_dir)
            except Exception:
                print(f"Warning: Could not clean up temporary directory {temp_dir}")


def create_windows_safe_temp_file(suffix="", prefix="tmp", dir=None, text=False):
    """Create a temporary file with Windows-safe cleanup."""
    import tempfile

    fd, filepath = tempfile.mkstemp(suffix=suffix, prefix=prefix, dir=dir, text=text)

    mode = "w" if text else "wb"
    file_handle = os.fdopen(fd, mode)

    return file_handle, filepath


class TestLogUtils:
    @classmethod
    def setup_class(cls):
        """setup_class"""
        pass

    @classmethod
    def teardown_class(cls):
        """teardown_class"""
        pass

    def test_get_stream_handler(self):
        level = log_utils.get_level("DEBUG")
        _, formatter = log_utils.get_logger_and_formatter("appname", "%Y-%m-%dT%H:%M:%S", False, "UTC")
        stream_hdlr = log_utils.get_stream_handler(level, formatter)
        assert isinstance(stream_hdlr, logging.StreamHandler)

    def test_check_filename_instance(self):
        filenames = "test1.log"
        with pytest.raises(TypeError) as exec_info:
            log_utils.check_filename_instance(filenames)
        assert type(exec_info.value) is TypeError
        assert filenames in str(exec_info.value)
        assert "Unable to parse filenames" in str(exec_info.value)

    @pytest.mark.skipif(sys.platform == "win32", reason="Unix/Linux/macOS-specific chmod test")
    def test_check_directory_permissions(self):
        """Test directory permission checking (Unix/Linux/macOS)."""
        directory = os.path.join(tempfile.gettempdir(), "test_permission")

        if os.path.exists(directory):
            try:
                os.chmod(directory, 0o755)
                log_utils.delete_file(directory)
            except OSError:
                pass

        try:
            os.makedirs(directory, mode=0, exist_ok=True)
            assert os.path.exists(directory)
            with pytest.raises(PermissionError) as exec_info:
                log_utils.check_directory_permissions(directory)
            assert type(exec_info.value) is PermissionError
            assert "Unable to access directory" in str(exec_info.value)
        finally:
            if os.path.exists(directory):
                try:
                    os.chmod(directory, 0o755)
                    log_utils.delete_file(directory)
                except OSError:
                    pass

        assert not os.path.exists(directory)

        with tempfile.TemporaryDirectory() as temp_dir:
            readonly_parent = os.path.join(temp_dir, "readonly")
            os.makedirs(readonly_parent, mode=0o555)
            try:
                non_existent = os.path.join(readonly_parent, "non-existent-directory")
                with pytest.raises(PermissionError) as exec_info:
                    log_utils.check_directory_permissions(non_existent)
                assert type(exec_info.value) is PermissionError
                assert "Unable to create directory" in str(exec_info.value)
            finally:
                os.chmod(readonly_parent, 0o755)

    def test_remove_old_logs(self):
        directory = os.path.join(tempfile.gettempdir(), "test_remove_logs")
        os.makedirs(directory, mode=0o755, exist_ok=True)
        assert os.path.exists(directory)

        with tempfile.NamedTemporaryFile(dir=directory, suffix=".gz", delete=False) as tmpfile:
            file_path = tmpfile.name
            old_time = time.time() - 2 * 24 * 60 * 60
            os.utime(file_path, (old_time, old_time))

        log_utils.remove_old_logs(directory, 1)
        assert not os.path.isfile(file_path)
        log_utils.delete_file(directory)
        assert not os.path.exists(directory)

    def test_delete_file(self):
        """Test delete_file with standard Unix/Linux file handling."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False) as tmp_file:
            file_path = tmp_file.name
            tmp_file.write("test content")

        assert os.path.isfile(file_path)
        log_utils.delete_file(file_path)
        assert not os.path.isfile(file_path)

    def test_is_older_than_x_days(self):
        """Test is_older_than_x_days with standard Unix/Linux file handling."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False) as tmp_file:
            file_path = tmp_file.name
            tmp_file.write("test content")

        try:
            assert os.path.isfile(file_path)

            result = log_utils.is_older_than_x_days(file_path, 1)
            assert not result

            result = log_utils.is_older_than_x_days(file_path, 5)
            assert not result

            log_utils.delete_file(file_path)
            assert not os.path.isfile(file_path)
        finally:
            if os.path.exists(file_path):
                os.unlink(file_path)

    def test_get_level(self):
        level = log_utils.get_level(11111111)
        assert level == logging.INFO

        level = log_utils.get_level("")
        assert level == logging.INFO

        level = log_utils.get_level("INFO")
        assert level == logging.INFO

        level = log_utils.get_level("DEBUG")
        assert level == logging.DEBUG

        level = log_utils.get_level("WARNING")
        assert level == logging.WARNING

        level = log_utils.get_level("ERROR")
        assert level == logging.ERROR

        level = log_utils.get_level("CRITICAL")
        assert level == logging.CRITICAL

    def test_get_log_path(self):
        import sys

        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = "test.log"
            result = log_utils.get_log_path(temp_dir, test_file)
            assert result == os.path.join(temp_dir, test_file)

            new_dir = os.path.join(temp_dir, "newdir")
            result = log_utils.get_log_path(new_dir, test_file)
            assert result == os.path.join(new_dir, test_file)
            assert os.path.exists(new_dir)

            if sys.platform != "win32":
                readonly_dir = os.path.join(temp_dir, "readonly")
                os.makedirs(readonly_dir, mode=0o555)
                try:
                    with pytest.raises(PermissionError) as exc_info:
                        log_utils.get_log_path(readonly_dir, test_file)
                    assert "Unable to access directory" in str(exc_info.value)
                finally:
                    os.chmod(readonly_dir, 0o755)
                    os.rmdir(readonly_dir)

    def test_get_format(self):
        show_location = True
        name = "test1"
        timezone = "UTC"
        result = log_utils.get_format(show_location, name, log_utils.get_timezone_offset_at(timezone, 1705320000))
        assert f"[{name}]:" in result
        assert "[%(filename)s:%(funcName)s:%(lineno)d]:" in result
        assert "%(message)s" in result

        show_location = False
        name = "test2"
        timezone = "America/Los_Angeles"
        result = log_utils.get_format(show_location, name, log_utils.get_timezone_offset_at(timezone, 1705320000))
        assert f"[{name}]:" in result
        assert "%(message)s" in result

        show_location = False
        name = "test3"
        timezone = "Australia/Queensland"
        result = log_utils.get_format(show_location, name, log_utils.get_timezone_offset_at(timezone, 1705320000))
        expected_base_format = "[%(asctime)s.%(msecs)03d"
        assert result.startswith(expected_base_format)
        assert f"]:[%(levelname)s]:[{name}]:%(message)s" in result
        import re

        offset_pattern = r"\[%\(asctime\)s\.%\(msecs\)03d([+-]\d{4})\]"
        match = re.search(offset_pattern, result)
        assert match is not None, f"No timezone offset found in format: {result}"
        offset = match.group(1)
        assert re.match(r"[+-]\d{4}", offset), f"Invalid timezone offset format: {offset}"

    def test_gzip_file_with_sufix(self):
        """Test gzip_file_with_sufix with standard Unix/Linux file handling."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False) as tmp_file:
            file_path = tmp_file.name
            tmp_file.write("test content for gzip")

        try:
            assert os.path.isfile(file_path)
            sufix = "test1"
            result = log_utils.gzip_file_with_sufix(file_path, sufix)
            file_path_no_suffix = file_path.split(".")[0]
            assert result == f"{file_path_no_suffix}_{sufix}.log.gz"

            if os.path.exists(result):
                os.unlink(result)
            assert not os.path.isfile(result)

        finally:
            if os.path.exists(file_path):
                os.unlink(file_path)

        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = os.path.join(temp_dir, "non-existent-directory", "test2.log")
            sufix = "test2"
            result = log_utils.gzip_file_with_sufix(file_path, sufix)
            assert result is None

    def test_get_timezone_function(self):
        timezone = "UTC"
        result = log_utils.get_timezone_function(timezone)
        assert result.__name__ in ["gmtime", "localtime"]

        timezone = "localtime"
        result = log_utils.get_timezone_function(timezone)
        assert result.__name__ == "localtime"

        timezone = "America/Los_Angeles"
        result = log_utils.get_timezone_function(timezone)
        assert result.__name__ in ["<lambda>", "localtime"]

    def test_write_stderr(self):
        """Test write_stderr function output"""
        stderr_capture = io.StringIO()
        with contextlib.redirect_stderr(stderr_capture):
            log_utils.write_stderr("Test error message")

        output = stderr_capture.getvalue()
        assert "ERROR" in output
        assert "Test error message" in output
        assert output.startswith("[")

    def test_write_stderr_with_timezone_error(self):
        """Test write_stderr fallback when timezone fails"""
        original_tz = os.environ.get("LOG_TIMEZONE")
        os.environ["LOG_TIMEZONE"] = "Invalid/Timezone"

        try:
            stderr_capture = io.StringIO()
            with contextlib.redirect_stderr(stderr_capture):
                log_utils.write_stderr("Test fallback message")

            output = stderr_capture.getvalue()
            assert "ERROR" in output
            assert "Test fallback message" in output
        finally:
            if original_tz is not None:
                os.environ["LOG_TIMEZONE"] = original_tz
            elif "LOG_TIMEZONE" in os.environ:
                del os.environ["LOG_TIMEZONE"]

    def test_get_logger_and_formatter(self):
        """Test get_logger_and_formatter function"""
        name = "test_logger"
        datefmt = "%Y-%m-%d %H:%M:%S"
        show_location = True
        timezone = "UTC"

        logger, formatter = log_utils.get_logger_and_formatter(name, datefmt, show_location, timezone)

        assert isinstance(logger, logging.Logger)
        assert isinstance(formatter, logging.Formatter)
        assert logger.name == name
        assert formatter.datefmt == datefmt

    def test_get_logger_and_formatter_cleanup(self):
        """Test that get_logger_and_formatter properly cleans up existing handlers"""
        name = "test_cleanup_logger"

        logger = logging.getLogger(name)
        handler = logging.StreamHandler()
        logger.addHandler(handler)
        initial_handler_count = len(logger.handlers)
        assert initial_handler_count > 0

        new_logger, formatter = log_utils.get_logger_and_formatter(name, "%Y-%m-%d", False, "UTC")

        assert new_logger is logger
        assert len(new_logger.handlers) == 0

    def test_timezone_offset_caching(self):
        """Test get_timezone_offset_at function via get_format"""
        format1 = log_utils.get_format(False, "test", log_utils.get_timezone_offset_at("UTC", 1705320000))
        format2 = log_utils.get_format(False, "test", log_utils.get_timezone_offset_at("UTC", 1705320000))
        assert "+0000" in format1
        assert format1 == format2

        format3 = log_utils.get_format(False, "test", log_utils.get_timezone_offset_at("localtime", 1705320000))
        assert format3 is not None

    def test_stderr_timezone_caching(self):
        """Test get_stderr_timezone function via write_stderr"""
        original_tz = os.environ.get("LOG_TIMEZONE")
        os.environ["LOG_TIMEZONE"] = "UTC"

        try:
            stderr_capture = io.StringIO()
            with contextlib.redirect_stderr(stderr_capture):
                log_utils.write_stderr("Test UTC message")

            output = stderr_capture.getvalue()
            assert "+0000" in output or "Z" in output or ("]:[ERROR]:" in output and "Test UTC message" in output)
        finally:
            if original_tz is not None:
                os.environ["LOG_TIMEZONE"] = original_tz
            elif "LOG_TIMEZONE" in os.environ:
                del os.environ["LOG_TIMEZONE"]

    def test_stderr_timezone_localtime(self):
        """Test get_stderr_timezone with localtime"""
        original_tz = os.environ.get("LOG_TIMEZONE")
        os.environ["LOG_TIMEZONE"] = "localtime"

        try:
            stderr_capture = io.StringIO()
            with contextlib.redirect_stderr(stderr_capture):
                log_utils.write_stderr("Test localtime message")

            output = stderr_capture.getvalue()
            assert "Test localtime message" in output
        finally:
            if original_tz is not None:
                os.environ["LOG_TIMEZONE"] = original_tz
            elif "LOG_TIMEZONE" in os.environ:
                del os.environ["LOG_TIMEZONE"]

    def test_get_level_edge_cases(self):
        """Test get_level with various edge cases"""
        level = log_utils.get_level(None)
        assert level == logging.INFO

        level = log_utils.get_level("")
        assert level == logging.INFO

        level = log_utils.get_level("debug")
        assert level == logging.DEBUG

        level = log_utils.get_level("WARN")
        assert level == logging.WARNING

        level = log_utils.get_level("crit")
        assert level == logging.CRITICAL

    def test_is_older_than_x_days_edge_cases(self):
        """Test is_older_than_x_days with edge cases"""
        with tempfile.NamedTemporaryFile() as tmp_file:
            import time

            time.sleep(0.001)
            result = log_utils.is_older_than_x_days(tmp_file.name, 0)
            assert result

            with pytest.raises(FileNotFoundError):
                log_utils.is_older_than_x_days("/non/existent/file.log", 1)

            with pytest.raises(ValueError):
                log_utils.is_older_than_x_days(tmp_file.name, "invalid")

    def test_delete_file_edge_cases(self):
        """Test delete_file with different file types"""
        non_existent = os.path.join(tempfile.gettempdir(), "non_existent_file_test.log")
        with pytest.raises(FileNotFoundError):
            log_utils.delete_file(non_existent)

    def test_gzip_file_error_handling(self):
        """Test gzip_file_with_sufix error handling"""
        non_existent = os.path.join(tempfile.gettempdir(), "non_existent_gzip_test.log")
        result = log_utils.gzip_file_with_sufix(non_existent, "test")
        assert result is None

    def test_remove_old_logs_edge_cases(self):
        """Test remove_old_logs with edge cases"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_utils.remove_old_logs(temp_dir, 0)

            log_utils.remove_old_logs(temp_dir, -1)

            log_utils.remove_old_logs("/non/existent/directory", 1)

    def test_check_directory_permissions_caching(self):
        """Test that directory permission checking uses caching"""
        with tempfile.TemporaryDirectory() as temp_dir:
            log_utils.check_directory_permissions(temp_dir)

            log_utils.check_directory_permissions(temp_dir)

            assert temp_dir in log_utils._checked_directories

    def test_check_directory_permissions_cache_eviction(self):
        """Test cache eviction when max directories reached"""
        original_max = log_utils._max_cached_directories
        original_cache = log_utils._checked_directories.copy()

        try:
            log_utils._max_cached_directories = 2
            log_utils._checked_directories.clear()

            with tempfile.TemporaryDirectory() as temp_dir1:
                with tempfile.TemporaryDirectory() as temp_dir2:
                    with tempfile.TemporaryDirectory() as temp_dir3:
                        log_utils.check_directory_permissions(temp_dir1)
                        log_utils.check_directory_permissions(temp_dir2)
                        assert len(log_utils._checked_directories) == 2

                        log_utils.check_directory_permissions(temp_dir3)
                        assert len(log_utils._checked_directories) == 2
                        assert temp_dir3 in log_utils._checked_directories
        finally:
            log_utils._max_cached_directories = original_max
            log_utils._checked_directories = original_cache

    def test_handler_close_error_handling(self):
        """Test error handling when closing handlers in get_logger_and_formatter"""
        name = "test_handler_error"

        logger = logging.getLogger(name)

        class ErrorHandler(logging.StreamHandler):
            def close(self):
                raise OSError("Test error")

        error_handler = ErrorHandler()
        logger.addHandler(error_handler)

        new_logger, formatter = log_utils.get_logger_and_formatter(name, "%Y-%m-%d", False, "UTC")

        assert new_logger is logger
        assert len(new_logger.handlers) == 0

    @pytest.mark.skipif(sys.platform == "win32", reason="Unix/Linux/macOS-specific chmod test")
    def test_remove_old_logs_file_error(self):
        """Test remove_old_logs error handling when file deletion fails"""
        with tempfile.TemporaryDirectory() as temp_dir:
            gz_file = os.path.join(temp_dir, "test.gz")
            with open(gz_file, "wb") as f:
                f.write(b"test content")

            old_time = time.time() - 2 * 24 * 60 * 60
            os.utime(gz_file, (old_time, old_time))

            os.chmod(temp_dir, 0o555)

            try:
                stderr_capture = io.StringIO()
                with contextlib.redirect_stderr(stderr_capture):
                    log_utils.remove_old_logs(temp_dir, 1)

                output = stderr_capture.getvalue()
                assert "Unable to delete old log" in output
            finally:
                os.chmod(temp_dir, 0o755)

    def test_remove_old_logs_directory_error(self):
        """Test remove_old_logs error handling when directory scan fails"""
        import unittest.mock
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp_dir:
            test_dir = os.path.join(temp_dir, "test_dir")
            os.makedirs(test_dir)

            original_path_glob = Path.glob

            def mock_glob(self, pattern):
                if str(self) == test_dir:
                    raise OSError("Mocked directory scan error")
                return original_path_glob(self, pattern)

            try:
                with unittest.mock.patch.object(Path, "glob", mock_glob):
                    stderr_capture = io.StringIO()
                    with contextlib.redirect_stderr(stderr_capture):
                        log_utils.remove_old_logs(test_dir, 1)

                    output = stderr_capture.getvalue()
                    assert "Unable to scan directory for old logs" in output
            finally:
                Path.glob = original_path_glob

    def test_delete_file_special_file(self):
        """Test delete_file with special file types"""
        with tempfile.TemporaryDirectory() as temp_dir:
            target_file = os.path.join(temp_dir, "target.txt")
            link_file = os.path.join(temp_dir, "link.txt")

            with open(target_file, "w") as f:
                f.write("test content")

            os.symlink(target_file, link_file)
            assert os.path.exists(link_file)
            assert os.path.islink(link_file)

            result = log_utils.delete_file(link_file)
            assert result
            assert not os.path.exists(link_file)

    @pytest.mark.skipif(sys.platform == "win32", reason="Unix/Linux/macOS-specific chmod test")
    def test_get_log_path_permission_error(self):
        """Test get_log_path when directory exists but is not writable (Unix/Linux/macOS)"""
        with tempfile.TemporaryDirectory() as temp_dir:
            readonly_dir = os.path.join(temp_dir, "readonly")
            os.makedirs(readonly_dir)
            os.chmod(readonly_dir, 0o555)

            try:
                with pytest.raises(PermissionError) as exc_info:
                    log_utils.get_log_path(readonly_dir, "test.log")
                assert "Unable to access directory" in str(exc_info.value) or "Unable to write to log directory" in str(
                    exc_info.value
                )
            finally:
                os.chmod(readonly_dir, 0o755)

    @pytest.mark.skipif(sys.platform == "win32", reason="Unix/Linux/macOS-specific chmod test")
    def test_gzip_file_io_error(self):
        """Test gzip_file_with_sufix error handling during compression (Unix/Linux/macOS)"""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = os.path.join(temp_dir, "test.log")
            with open(test_file, "w") as f:
                f.write("test content")

            os.chmod(temp_dir, 0o555)

            try:
                stderr_capture = io.StringIO()
                with contextlib.redirect_stderr(stderr_capture):
                    with pytest.raises(OSError):
                        log_utils.gzip_file_with_sufix(test_file, "test")

                output = stderr_capture.getvalue()
                assert "Unable to gzip log file" in output
            finally:
                os.chmod(temp_dir, 0o755)

    @pytest.mark.skipif(sys.platform == "win32", reason="Unix/Linux/macOS-specific chmod test")
    def test_gzip_file_deletion_error(self):
        """Test gzip_file_with_sufix error when source file deletion fails"""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = os.path.join(temp_dir, "test.log")
            with open(test_file, "w") as f:
                f.write("test content")

            result = log_utils.gzip_file_with_sufix(test_file, "test")
            assert result is not None
            assert result.endswith("_test.log.gz")

            if os.path.exists(result):
                os.unlink(result)

    def test_write_stderr_fallback(self):
        """Test write_stderr fallback when timezone operations fail"""
        original_get_stderr_tz = log_utils.get_stderr_timezone

        def mock_error_timezone():
            raise KeyError("Mock timezone error")

        try:
            log_utils.get_stderr_timezone = mock_error_timezone

            stderr_capture = io.StringIO()
            with contextlib.redirect_stderr(stderr_capture):
                log_utils.write_stderr("Test fallback message")

            output = stderr_capture.getvalue()
            assert "Test fallback message" in output
            assert "ERROR" in output
        finally:
            log_utils.get_stderr_timezone = original_get_stderr_tz

    def test_stderr_timezone_with_special_timezone(self):
        """Test get_stderr_timezone with different timezone configurations"""
        original_tz = os.environ.get("LOG_TIMEZONE")

        try:
            os.environ["LOG_TIMEZONE"] = "Europe/London"
            log_utils.get_stderr_timezone.cache_clear()

            stderr_capture = io.StringIO()
            with contextlib.redirect_stderr(stderr_capture):
                log_utils.write_stderr("Test timezone message")

            output = stderr_capture.getvalue()
            assert "Test timezone message" in output

        finally:
            if original_tz is not None:
                os.environ["LOG_TIMEZONE"] = original_tz
            elif "LOG_TIMEZONE" in os.environ:
                del os.environ["LOG_TIMEZONE"]
            log_utils.get_stderr_timezone.cache_clear()

    def test_check_filename_instance_edge_cases(self):
        """Test check_filename_instance with more edge cases."""
        with pytest.raises(TypeError):
            log_utils.check_filename_instance(123)

        with pytest.raises(TypeError):
            log_utils.check_filename_instance(None)

        with pytest.raises(TypeError):
            log_utils.check_filename_instance({"file": "test.log"})

        log_utils.check_filename_instance(["test.log", "test2.log"])
        log_utils.check_filename_instance(("test.log", "test2.log"))
        log_utils.check_filename_instance([])
        log_utils.check_filename_instance(())

    def test_lru_cache_behavior_verification(self):
        """Test LRU cache behavior in timezone functions."""
        log_utils.get_timezone_function.cache_clear()
        log_utils._get_zone_offset.cache_clear()

        initial_cache = log_utils.get_timezone_function.cache_info()
        assert initial_cache.currsize == 0

        func1 = log_utils.get_timezone_function("UTC")
        func2 = log_utils.get_timezone_function("UTC")
        func3 = log_utils.get_timezone_function("localtime")

        cache_info = log_utils.get_timezone_function.cache_info()
        assert cache_info.currsize == 2
        assert cache_info.hits >= 1

        offset1 = log_utils.get_timezone_offset_at("UTC", 1705320000)
        offset2 = log_utils.get_timezone_offset_at("UTC", 1705320000)
        assert offset1 == offset2

        offset_cache = log_utils._get_zone_offset.cache_info()
        assert offset_cache.currsize >= 1
        assert offset_cache.hits >= 1

    def test_thread_safety_directory_check(self):
        """Test thread safety of directory permission checking."""
        import concurrent.futures

        errors = []
        checked_dirs = []

        def check_directory_worker(worker_id):
            """Worker function to check directory permissions concurrently."""
            try:
                with tempfile.TemporaryDirectory(prefix=f"thread_test_{worker_id}_") as _temp_dir:
                    checked_dirs.append(_temp_dir)

                    for _ in range(5):
                        log_utils.check_directory_permissions(_temp_dir)

                    return _temp_dir
            except Exception as e:
                errors.append(f"Worker {worker_id}: {str(e)}")
                return None

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                futures = [executor.submit(check_directory_worker, i) for i in range(5)]
                results = [future.result() for future in concurrent.futures.as_completed(futures)]

            assert len(errors) == 0, f"Thread safety errors: {errors}"
            assert len([r for r in results if r is not None]) == 5

        finally:
            pass

    def test_gzip_compression_levels(self):
        """Test gzip compression with different scenarios."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = os.path.join(temp_dir, "large_test.log")
            test_content = "This is a test log entry.\n" * 1000

            with open(test_file, "w") as f:
                f.write(test_content)

            result = log_utils.gzip_file_with_sufix(test_file, "compressed")
            assert result is not None
            assert result.endswith("_compressed.log.gz")
            assert os.path.exists(result)
            assert not os.path.exists(test_file)

            import gzip

            with gzip.open(result, "rt") as f:
                decompressed_content = f.read()
            assert decompressed_content == test_content

    def test_get_timezone_function_edge_cases(self):
        """Test get_timezone_function with various timezone inputs."""
        utc_func = log_utils.get_timezone_function("UTC")
        assert utc_func.__name__ in ["gmtime", "localtime"]

        local_func = log_utils.get_timezone_function("localtime")
        assert local_func.__name__ == "localtime"

        utc_upper = log_utils.get_timezone_function("UTC")
        utc_lower = log_utils.get_timezone_function("utc")
        assert utc_upper is utc_lower
        assert utc_upper.__name__ in ["gmtime", "localtime"]

        custom_func = log_utils.get_timezone_function("America/New_York")
        assert custom_func.__name__ in ["<lambda>", "localtime"]

        time_tuple = custom_func(1705320000)
        assert len(time_tuple) == 9

    def test_cache_eviction_stress_test(self):
        """Test cache eviction under stress conditions."""
        original_max = log_utils._max_cached_directories
        try:
            log_utils._max_cached_directories = 3

            temp_dirs = []
            for i in range(10):
                temp_dir_context = tempfile.TemporaryDirectory(prefix=f"eviction_test_{i}_")
                temp_dir = temp_dir_context.__enter__()
                temp_dirs.append((temp_dir, temp_dir_context))

                if i == 0:
                    log_utils._checked_directories.clear()

                log_utils.check_directory_permissions(temp_dir)

                with log_utils._directory_lock:
                    cache_size = len(log_utils._checked_directories)
                assert cache_size <= 3, f"Cache size {cache_size} exceeds limit of 3"

            with log_utils._directory_lock:
                final_cache_size = len(log_utils._checked_directories)
            assert final_cache_size <= 3
            assert final_cache_size > 0

        finally:
            for _temp_dir, temp_dir_context in temp_dirs:
                temp_dir_context.__exit__(None, None, None)
            log_utils._max_cached_directories = original_max

    def test_error_handling_comprehensive(self):
        """Test comprehensive error handling scenarios."""
        assert log_utils.get_level(None) == logging.INFO
        assert log_utils.get_level([]) == logging.INFO
        assert log_utils.get_level({}) == logging.INFO
        assert log_utils.get_level(object()) == logging.INFO

        assert log_utils.get_level("INVALID_LEVEL") == logging.INFO
        assert log_utils.get_level("") == logging.INFO
        assert log_utils.get_level("   ") == logging.INFO

    def test_path_operations_edge_cases(self):
        """Test path operations with edge cases."""
        with tempfile.TemporaryDirectory() as temp_dir:
            nested_dir = os.path.join(temp_dir, "level1", "level2", "level3")
            result = log_utils.get_log_path(nested_dir, "nested.log")
            assert result == os.path.join(nested_dir, "nested.log")
            assert os.path.exists(nested_dir)

            special_file = "test-file_with.special@chars.log"
            result = log_utils.get_log_path(temp_dir, special_file)
            assert result == os.path.join(temp_dir, special_file)

    def test_timezone_offset_various_timezones(self):
        """Test timezone offset calculation for various timezones."""
        log_utils._get_zone_offset.cache_clear()

        timezones = [
            ("UTC", "+0000"),
            ("Europe/London", None),
            ("Asia/Tokyo", "+0900"),
            ("America/Los_Angeles", None),
            ("localtime", None),
        ]

        for tz, expected_offset in timezones:
            try:
                offset = log_utils.get_timezone_offset_at(tz, 1705320000)
            except Exception as e:
                pytest.skip(f"Timezone {tz} not available: {e}")

            assert isinstance(offset, str)
            assert len(offset) == 5
            assert offset[0] in ["+", "-"]

            if expected_offset:
                assert offset == expected_offset

    def test_formatter_and_logger_integration(self):
        """Test integration between get_logger_and_formatter and other utilities."""
        name = "integration_test"
        datefmt = "%Y-%m-%d %H:%M:%S"

        timezones = ["UTC", "localtime", "Europe/Berlin"]

        for timezone in timezones:
            try:
                logger, formatter = log_utils.get_logger_and_formatter(name, datefmt, True, timezone)
                format_str = log_utils.get_format(True, name, log_utils.get_timezone_offset_at(timezone, 1705320000))
                tz_func = log_utils.get_timezone_function(timezone)
            except Exception as e:
                pytest.skip(f"Timezone {timezone} not available: {e}")

            assert logger.name == name
            assert isinstance(formatter, logging.Formatter)
            assert formatter.datefmt == datefmt

            assert f"[{name}]:" in format_str
            assert "[%(filename)s:%(funcName)s:%(lineno)d]:" in format_str

            assert callable(tz_func)

    def test_memory_efficiency_verification(self):
        """Test memory efficiency of caching mechanisms."""
        import sys

        log_utils.get_timezone_function.cache_clear()
        log_utils._get_zone_offset.cache_clear()
        log_utils.get_stderr_timezone.cache_clear()
        log_utils._checked_directories.clear()

        initial_refs = sys.getrefcount(log_utils.get_timezone_function)

        for i in range(100):
            log_utils.get_timezone_function("UTC")
            log_utils.get_timezone_offset_at("UTC", 1705320000)
            log_utils.get_format(False, f"test_{i}", log_utils.get_timezone_offset_at("UTC", 1705320000))

        final_refs = sys.getrefcount(log_utils.get_timezone_function)
        ref_growth = final_refs - initial_refs
        assert ref_growth < 50, f"Memory leak detected: reference count grew by {ref_growth}"

    def test_directory_permissions_double_checked_locking(self):
        """Test the double-checked locking pattern in check_directory_permissions."""
        import threading

        with tempfile.TemporaryDirectory() as temp_dir:
            log_utils._checked_directories.clear()

            barrier = threading.Barrier(2)
            results = []

            def worker():
                barrier.wait()
                log_utils.check_directory_permissions(temp_dir)
                results.append(temp_dir in log_utils._checked_directories)

            threads = [threading.Thread(target=worker) for _ in range(2)]
            for t in threads:
                t.start()

            for t in threads:
                t.join()

            assert all(results)
            assert temp_dir in log_utils._checked_directories

    @pytest.mark.skipif(sys.platform == "win32", reason="Unix/Linux/macOS-specific FIFO test")
    def test_delete_file_special_file_coverage(self):
        """Test delete_file with special file that exists but is neither file nor dir."""
        with tempfile.TemporaryDirectory() as temp_dir:
            fifo_path = os.path.join(temp_dir, "test_fifo")
            try:
                os.mkfifo(fifo_path)
                assert os.path.exists(fifo_path)
                assert not os.path.isfile(fifo_path)
                assert not os.path.isdir(fifo_path)

                result = log_utils.delete_file(fifo_path)
                assert result
                assert not os.path.exists(fifo_path)
            except OSError:
                pytest.skip("FIFO creation not supported on this system")

    def test_stderr_timezone_fallback_exception(self):
        """Test get_stderr_timezone fallback when ZoneInfo raises exception."""
        original_tz = os.environ.get("LOG_TIMEZONE")

        try:
            os.environ["LOG_TIMEZONE"] = "Invalid/NonExistent/Timezone"
            log_utils.get_stderr_timezone.cache_clear()

            result = log_utils.get_stderr_timezone()
            assert result is None

        finally:
            if original_tz is not None:
                os.environ["LOG_TIMEZONE"] = original_tz
            elif "LOG_TIMEZONE" in os.environ:
                del os.environ["LOG_TIMEZONE"]
            log_utils.get_stderr_timezone.cache_clear()

    def test_write_stderr_local_timezone_path(self):
        """Test write_stderr when using local timezone (tz is None)."""
        original_tz = os.environ.get("LOG_TIMEZONE")

        try:
            os.environ["LOG_TIMEZONE"] = "localtime"
            log_utils.get_stderr_timezone.cache_clear()

            stderr_capture = io.StringIO()
            with contextlib.redirect_stderr(stderr_capture):
                log_utils.write_stderr("Test local timezone message")

            output = stderr_capture.getvalue()
            assert "Test local timezone message" in output
            assert "ERROR" in output

        finally:
            if original_tz is not None:
                os.environ["LOG_TIMEZONE"] = original_tz
            elif "LOG_TIMEZONE" in os.environ:
                del os.environ["LOG_TIMEZONE"]
            log_utils.get_stderr_timezone.cache_clear()

    @pytest.mark.skipif(sys.platform == "win32", reason="Unix/Linux/macOS-specific chmod test")
    def test_get_log_path_write_permission_error(self):
        """Test get_log_path when directory exists but write check fails (Unix/Linux/macOS)."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_dir = os.path.join(temp_dir, "non_writable")
            os.makedirs(test_dir)

            log_utils._checked_directories.add(test_dir)

            os.chmod(test_dir, 0o555)

            try:
                with pytest.raises(PermissionError) as exc_info:
                    log_utils.get_log_path(test_dir, "test.log")

                assert "Unable to write to log directory" in str(exc_info.value)

            finally:
                os.chmod(test_dir, 0o755)
                log_utils._checked_directories.discard(test_dir)

    def test_timezone_offset_fallback_exception(self):
        """Test get_timezone_offset_at fallback when ZoneInfo raises exception."""
        log_utils._get_zone_offset.cache_clear()

        result = log_utils.get_timezone_offset_at("Invalid/Timezone/That/Does/Not/Exist", 1705320000)

        assert isinstance(result, str)
        assert len(result) == 5
        assert result[0] in ["+", "-"]

    def test_gzip_file_source_deletion_error_coverage(self):
        """Test gzip_file_with_sufix when source file deletion fails."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = os.path.join(temp_dir, "test.log")
            with open(test_file, "w") as f:
                f.write("test content")

            import unittest.mock
            from pathlib import Path

            original_unlink = Path.unlink

            def mock_unlink(self):
                if str(self) == test_file:
                    raise OSError("Mock deletion error")
                return original_unlink(self)

            try:
                stderr_capture = io.StringIO()
                with contextlib.redirect_stderr(stderr_capture):
                    with unittest.mock.patch.object(Path, "unlink", mock_unlink):
                        with pytest.raises(OSError):
                            log_utils.gzip_file_with_sufix(test_file, "test")

                output = stderr_capture.getvalue()
                assert "Unable to delete source log file" in output

            finally:
                Path.unlink = original_unlink

    def test_get_timezone_function_utc_fallback(self):
        """Test get_timezone_function UTC fallback when ZoneInfo UTC fails."""
        log_utils.get_timezone_function.cache_clear()

        import unittest.mock

        def mock_zoneinfo(key):
            if key == "UTC":
                raise KeyError("Mock UTC timezone error")
            from zoneinfo import ZoneInfo

            return ZoneInfo(key)

        try:
            with unittest.mock.patch("pythonlogs.core.log_utils.ZoneInfo", side_effect=mock_zoneinfo):
                result = log_utils.get_timezone_function("UTC")

                assert result.__name__ == "localtime"

        finally:
            log_utils.get_timezone_function.cache_clear()

    def test_get_timezone_function_custom_timezone_fallback(self):
        """Test get_timezone_function custom timezone fallback."""
        log_utils.get_timezone_function.cache_clear()

        import unittest.mock

        def mock_zoneinfo(key):
            if key == "Custom/Timezone":
                raise KeyError("Mock custom timezone error")
            from zoneinfo import ZoneInfo

            return ZoneInfo(key)

        try:
            with unittest.mock.patch("pythonlogs.core.log_utils.ZoneInfo", side_effect=mock_zoneinfo):
                result = log_utils.get_timezone_function("Custom/Timezone")

                assert result.__name__ == "localtime"

        finally:
            log_utils.get_timezone_function.cache_clear()

    def test_gzip_file_osioerror_handling(self):
        """Test gzip_file_with_sufix OSError/IOError handling during compression."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = os.path.join(temp_dir, "test_osioerror.log")
            with open(test_file, "w") as f:
                f.write("test content for OSError test")

            import unittest.mock

            def mock_gzip_open(*args, **kwargs):
                raise OSError("Mock OSError during gzip compression")

            try:
                with unittest.mock.patch("gzip.open", side_effect=mock_gzip_open):
                    stderr_capture = io.StringIO()
                    with contextlib.redirect_stderr(stderr_capture):
                        with pytest.raises(OSError) as exc_info:
                            log_utils.gzip_file_with_sufix(test_file, "osioerror_test")

                    output = stderr_capture.getvalue()
                    assert "Unable to gzip log file" in output
                    assert test_file in output
                    assert "Mock OSError during gzip compression" in output

                    assert "Mock OSError during gzip compression" in str(exc_info.value)

            finally:
                if os.path.exists(test_file):
                    os.unlink(test_file)

    def test_gzip_file_ioerror_handling(self):
        """Test gzip_file_with_sufix IOError handling during compression."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = os.path.join(temp_dir, "test_ioerror.log")
            with open(test_file, "w") as f:
                f.write("test content for IOError test")

            import unittest.mock

            def mock_copyfileobj(*args, **kwargs):
                raise OSError("Mock IOError during file copy")

            try:
                with unittest.mock.patch("shutil.copyfileobj", side_effect=mock_copyfileobj):
                    stderr_capture = io.StringIO()
                    with contextlib.redirect_stderr(stderr_capture):
                        with pytest.raises(IOError) as exc_info:
                            log_utils.gzip_file_with_sufix(test_file, "ioerror_test")

                    output = stderr_capture.getvalue()
                    assert "Unable to gzip log file" in output
                    assert test_file in output
                    assert "Mock IOError during file copy" in output

                    assert "Mock IOError during file copy" in str(exc_info.value)

            finally:
                if os.path.exists(test_file):
                    os.unlink(test_file)

    @pytest.mark.skipif(
        sys.platform == "win32", reason="Unix/Linux/macOS-specific test - Windows version in test_log_utils_windows.py"
    )
    def test_gzip_file_retry_mechanism_unix(self):
        """Test gzip retry mechanism on Unix/Linux/macOS systems."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = os.path.join(temp_dir, "test_retry_unix.log")
            with open(test_file, "w") as f:
                f.write("test content for Unix retry mechanism")

            result = log_utils.gzip_file_with_sufix(test_file, "unix_test")

            assert result is not None
            assert result.endswith("_unix_test.log.gz")
            assert not os.path.exists(test_file)

            if result and os.path.exists(result):
                os.unlink(result)

    @pytest.mark.skipif(
        sys.platform == "win32", reason="Unix/Linux/macOS-specific test - Windows version in test_log_utils_windows.py"
    )
    def test_gzip_file_error_handling_unix(self):
        """Test gzip_file_with_sufix error handling on Unix/Linux/macOS systems."""
        result = log_utils.gzip_file_with_sufix("/non/existent/file.log", "test")
        assert result is None


class TestTimezoneFormatterTimestampReuse:
    """Test timestamps are reused only within the same second."""

    @staticmethod
    def _formatter(datefmt="%H:%M:%S"):
        formatter = log_utils.TimezoneFormatter(False, "reuse", "UTC", datefmt)
        calls = []

        def converter(seconds):
            calls.append(seconds)
            return time.gmtime(seconds)

        formatter.converter = converter
        return formatter, calls

    @staticmethod
    def _record(created):
        return logging.makeLogRecord({"created": created, "msecs": created % 1 * 1000})

    def test_same_second_is_converted_once(self):
        formatter, calls = self._formatter()
        texts = [formatter.formatTime(self._record(created), "%H:%M:%S") for created in (100.0, 100.25, 100.75)]
        assert texts == ["00:01:40"] * 3
        assert len(calls) == 1

    def test_each_second_gets_its_own_text(self):
        formatter, _ = self._formatter()
        texts = [formatter.formatTime(self._record(created), "%H:%M:%S") for created in (100.9, 101.0, 100.9)]
        assert texts == ["00:01:40", "00:01:41", "00:01:40"]

    def test_date_format_change_is_not_reused(self):
        formatter, _ = self._formatter()
        record = self._record(100.0)
        assert formatter.formatTime(record, "%H:%M:%S") == "00:01:40"
        assert formatter.formatTime(record, "%M:%S") == "01:40"

    @pytest.mark.parametrize("datefmt", [None, ""])
    def test_default_format_keeps_own_milliseconds(self, datefmt):
        formatter, _ = self._formatter(datefmt)
        texts = [formatter.formatTime(self._record(created), datefmt) for created in (100.25, 100.75)]
        assert texts == ["1970-01-01 00:01:40,250", "1970-01-01 00:01:40,750"]

    def test_messages_in_same_second_keep_own_milliseconds(self):
        formatter, _ = self._formatter()
        texts = [formatter.format(self._record(created)) for created in (100.25, 100.75)]
        assert [text[:20] for text in texts] == ["[00:01:40.250+0000]:", "[00:01:40.750+0000]:"]

    def test_negative_timestamps_do_not_share_a_second(self):
        formatter, _ = self._formatter()
        texts = [formatter.formatTime(self._record(created), "%H:%M:%S") for created in (0.5, -0.5)]
        assert texts == ["00:00:00", "23:59:59"]


class TestTimezoneFunctionUsesRecordTime:
    """Test named timezone converters honour the given timestamp."""

    @pytest.mark.parametrize(
        ("timezone", "seconds", "expected"),
        [
            ("Asia/Tokyo", 0, (1970, 1, 1, 9, 0, 0)),
            ("America/New_York", 1705320000, (2024, 1, 15, 7, 0, 0)),
            ("America/New_York", 1721044800, (2024, 7, 15, 8, 0, 0)),
            ("Asia/Tokyo", 0.9999999, (1970, 1, 1, 9, 0, 0)),
        ],
    )
    def test_converts_given_timestamp(self, timezone, seconds, expected):
        converter = log_utils.get_timezone_function(timezone)
        assert tuple(converter(seconds))[:6] == expected
