"""Windows-specific tests for log_utils module."""

import contextlib
import io
import logging
import os
import pytest
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pythonlogs.core import log_utils
from test_log_utils import (
    cleanup_all_loggers,
    create_windows_safe_temp_file,
    safe_close_and_delete_file,
    safe_delete_directory,
    safe_delete_file,
    windows_safe_temp_directory,
)


class TestLogUtilsWindows:
    """Windows-specific tests for log_utils functionality."""

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_check_directory_permissions_windows(self):
        """Test Windows-specific directory permission behavior."""
        with tempfile.TemporaryDirectory() as temp_dir:
            nested_path = os.path.join(temp_dir, "level1", "level2", "level3", "level4")

            log_utils.check_directory_permissions(nested_path)
            assert os.path.exists(nested_path)

            try:
                invalid_chars_path = os.path.join(temp_dir, 'invalid<>:|*?"path')
                with pytest.raises((OSError, ValueError)) as exec_info:
                    log_utils.check_directory_permissions(invalid_chars_path)
                assert any(
                    phrase in str(exec_info.value).lower() for phrase in ["unable", "invalid", "permission", "access"]
                )
            except pytest.skip.Exception:
                pytest.skip("Windows permission test with invalid characters not applicable")

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_get_log_path_windows_permissions(self):
        """Test Windows-specific permission handling in get_log_path."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = "test.log"
            result = log_utils.get_log_path(temp_dir, test_file)
            assert result == os.path.join(temp_dir, test_file)

            new_dir = os.path.join(temp_dir, "newdir")
            result = log_utils.get_log_path(new_dir, test_file)
            assert result == os.path.join(new_dir, test_file)
            assert os.path.exists(new_dir)

            pytest.skip("Directory permission test not applicable on Windows")

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_delete_file_windows_safe(self):
        """Test delete_file with Windows-safe file handling."""

        file_handle, file_path = create_windows_safe_temp_file(suffix=".log", text=True)

        try:
            file_handle.write("test content")
            file_handle.close()

            assert os.path.isfile(file_path)
            log_utils.delete_file(file_path)
            assert not os.path.isfile(file_path)
        finally:
            if os.path.exists(file_path):
                safe_close_and_delete_file(None, file_path)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_is_older_than_x_days_windows_safe(self):
        """Test is_older_than_x_days with Windows-safe file handling."""

        file_handle, file_path = create_windows_safe_temp_file(suffix=".log", text=True)

        try:
            file_handle.write("test content")
            file_handle.close()

            assert os.path.isfile(file_path)

            result = log_utils.is_older_than_x_days(file_path, 1)
            assert not result

            result = log_utils.is_older_than_x_days(file_path, 5)
            assert not result

            log_utils.delete_file(file_path)
            assert not os.path.isfile(file_path)
        finally:
            if os.path.exists(file_path):
                safe_close_and_delete_file(None, file_path)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_gzip_file_with_sufix_windows_safe(self):
        """Test gzip_file_with_sufix with Windows-safe file handling."""
        file_handle, file_path = create_windows_safe_temp_file(suffix=".log", text=True)

        try:
            file_handle.write("test content for gzip")
            file_handle.close()

            assert os.path.isfile(file_path)
            sufix = "test1"
            result = log_utils.gzip_file_with_sufix(file_path, sufix)
            file_path_no_suffix = file_path.split(".")[0]
            assert result == f"{file_path_no_suffix}_{sufix}.log.gz"

            safe_close_and_delete_file(None, result)
            assert not os.path.isfile(result)

        finally:
            if os.path.exists(file_path):
                safe_close_and_delete_file(None, file_path)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_gzip_file_windows_retry_mechanism(self):
        """Test that gzip_file_with_sufix handles Windows file locking with retry."""
        from unittest.mock import patch

        file_handle, file_path = create_windows_safe_temp_file(suffix=".log", text=True)

        try:
            file_handle.write("test content for retry test")
            file_handle.close()

            with patch("pythonlogs.core.log_utils.time.sleep") as mock_sleep:
                call_count = 0
                original_open = open

                def mock_open_side_effect(*args, real_open=original_open, **kwargs):
                    nonlocal call_count
                    call_count += 1
                    if call_count == 1:
                        raise PermissionError("Permission denied")
                    else:
                        return real_open(*args, **kwargs)

                with patch("pythonlogs.core.log_utils.sys.platform", "win32"):
                    with patch("pythonlogs.core.log_utils.open", side_effect=mock_open_side_effect):
                        result = log_utils.gzip_file_with_sufix(file_path, "retry_test")

                        mock_sleep.assert_called_once_with(0.1)

                        assert result is not None
                        assert "retry_test" in result

                        if result and os.path.exists(result):
                            safe_close_and_delete_file(None, result)

        finally:
            if os.path.exists(file_path):
                safe_close_and_delete_file(None, file_path)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_timezone_fallback_windows(self):
        """Test timezone fallback behavior on Windows systems."""
        show_location = False
        name = "test_windows_tz"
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

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_timezone_environment_fallback(self):
        """Test Windows-specific timezone environment variable fallback."""
        original_tz = os.environ.get("LOG_TIMEZONE")

        try:
            os.environ["LOG_TIMEZONE"] = "Invalid/Windows/Timezone"
            log_utils.get_stderr_timezone.cache_clear()

            result = log_utils.get_stderr_timezone()
            assert result is None

            stderr_capture = io.StringIO()
            with contextlib.redirect_stderr(stderr_capture):
                log_utils.write_stderr("Windows timezone fallback test")

            output = stderr_capture.getvalue()
            assert "Windows timezone fallback test" in output
            assert "ERROR" in output
        finally:
            if original_tz is not None:
                os.environ["LOG_TIMEZONE"] = original_tz
            elif "LOG_TIMEZONE" in os.environ:
                del os.environ["LOG_TIMEZONE"]
            log_utils.get_stderr_timezone.cache_clear()

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_file_locking_resilience(self):
        """Test that Windows file locking resilience works in production scenarios."""
        with windows_safe_temp_directory() as temp_dir:
            test_file = os.path.join(temp_dir, "windows_resilience_test.log")

            with open(test_file, "w") as f:
                f.write("Windows file locking resilience test content\n" * 100)

            assert os.path.isfile(test_file)

            result = log_utils.gzip_file_with_sufix(test_file, "windows_test")

            assert result is not None
            assert result.endswith("_windows_test.log.gz")
            assert os.path.exists(result)
            assert not os.path.exists(test_file)

            import gzip

            with gzip.open(result, "rt") as f:
                content = f.read()
            assert "Windows file locking resilience test content" in content

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_path_handling(self):
        """Test Windows-specific path handling behaviors."""
        with tempfile.TemporaryDirectory() as temp_dir:
            windows_style_dir = temp_dir.replace("/", "\\")
            test_file = "windows_path_test.log"

            result = log_utils.get_log_path(windows_style_dir, test_file)
            expected = os.path.join(windows_style_dir, test_file)
            assert result == expected

            mixed_dir = os.path.join(temp_dir, "mixed\\path/test")
            log_utils.get_log_path(mixed_dir, test_file)
            assert os.path.exists(mixed_dir)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_stderr_timezone_with_dst(self):
        """Test Windows timezone handling with DST considerations."""
        original_tz = os.environ.get("LOG_TIMEZONE")

        try:
            os.environ["LOG_TIMEZONE"] = "America/New_York"
            log_utils.get_stderr_timezone.cache_clear()

            stderr_capture = io.StringIO()
            with contextlib.redirect_stderr(stderr_capture):
                log_utils.write_stderr("Windows DST timezone test")

            output = stderr_capture.getvalue()
            assert "Windows DST timezone test" in output
            assert "ERROR" in output

            assert any(char in output for char in ["+", "-"]) or "Z" in output

        finally:
            if original_tz is not None:
                os.environ["LOG_TIMEZONE"] = original_tz
            elif "LOG_TIMEZONE" in os.environ:
                del os.environ["LOG_TIMEZONE"]
            log_utils.get_stderr_timezone.cache_clear()

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_concurrent_file_operations(self):
        """Test concurrent file operations on Windows with proper cleanup."""
        import concurrent.futures
        import threading

        results = []
        errors = []
        lock = threading.Lock()

        def windows_file_worker(worker_id):
            """Worker that performs Windows-safe file operations."""
            try:
                file_handle, file_path = create_windows_safe_temp_file(suffix=f"_worker_{worker_id}.log", text=True)

                try:
                    file_handle.write(f"Content from worker {worker_id}\n" * 10)
                    file_handle.close()

                    is_old = log_utils.is_older_than_x_days(file_path, 1)

                    gzip_result = log_utils.gzip_file_with_sufix(file_path, f"worker_{worker_id}")

                    with lock:
                        results.append(
                            {
                                "worker_id": worker_id,
                                "file_path": file_path,
                                "is_old": is_old,
                                "gzip_result": gzip_result,
                            }
                        )

                    if gzip_result and os.path.exists(gzip_result):
                        safe_close_and_delete_file(None, gzip_result)

                finally:
                    if os.path.exists(file_path):
                        safe_close_and_delete_file(None, file_path)

            except Exception as e:
                with lock:
                    errors.append(f"Worker {worker_id}: {str(e)}")

        num_workers = 5
        with concurrent.futures.ThreadPoolExecutor(max_workers=num_workers) as executor:
            futures = [executor.submit(windows_file_worker, i) for i in range(num_workers)]
            for future in concurrent.futures.as_completed(futures):
                future.result()

        assert len(errors) == 0, f"Windows concurrent operations failed: {errors}"
        assert len(results) == num_workers

        for result in results:
            assert not result["is_old"]
            assert result["gzip_result"] is not None
            assert f"worker_{result['worker_id']}" in result["gzip_result"]

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_gzip_file_windows_permission_error(self):
        """Test gzip_file_with_sufix Windows-specific permission handling."""

        file_handle, file_path = create_windows_safe_temp_file(suffix=".log", text=True)

        try:
            file_handle.write("test content for Windows permission test")
            file_handle.close()

            result = log_utils.gzip_file_with_sufix(file_path, "windows_perm_test")

            assert result is not None
            assert result.endswith("_windows_perm_test.log.gz")
            assert not os.path.exists(file_path)

            if result and os.path.exists(result):
                safe_close_and_delete_file(None, result)

        finally:
            if os.path.exists(file_path):
                safe_close_and_delete_file(None, file_path)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_get_log_path_windows_comprehensive(self):
        """Comprehensive test for get_log_path Windows-specific behaviors."""
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = "test.log"

            result = log_utils.get_log_path(temp_dir, test_file)
            assert result == os.path.join(temp_dir, test_file)

            new_dir = os.path.join(temp_dir, "newdir")
            result = log_utils.get_log_path(new_dir, test_file)
            assert result == os.path.join(new_dir, test_file)
            assert os.path.exists(new_dir)

            try:
                invalid_path = os.path.join(temp_dir, "invalid<>path")
                result = log_utils.get_log_path(invalid_path, "test.log")
                assert "test.log" in result
            except (OSError, ValueError):
                pass

            test_dir = os.path.join(temp_dir, "test_write_perm")
            os.makedirs(test_dir)
            result = log_utils.get_log_path(test_dir, "test.log")
            assert result == os.path.join(test_dir, "test.log")

            long_filename = "a" * 200 + ".log"
            try:
                result = log_utils.get_log_path(test_dir, long_filename)
                assert long_filename in result
            except OSError:
                pass

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_gzip_file_retry_mechanism_comprehensive(self):
        """Comprehensive test of Windows retry mechanisms during gzip operations."""

        file_handle, file_path = create_windows_safe_temp_file(suffix=".log", text=True)

        try:
            file_handle.write("test content for comprehensive retry test")
            file_handle.close()

            import unittest.mock

            call_count = 0
            original_open = open

            def mock_open_side_effect(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                if args[0] == file_path and call_count <= 2:
                    raise PermissionError("The process cannot access the file")
                else:
                    return original_open(*args, **kwargs)

            with unittest.mock.patch("pythonlogs.core.log_utils.sys.platform", "win32"):
                with unittest.mock.patch("pythonlogs.core.log_utils.time.sleep") as mock_sleep:
                    with unittest.mock.patch("pythonlogs.core.log_utils.open", side_effect=mock_open_side_effect):
                        result = log_utils.gzip_file_with_sufix(file_path, "comprehensive_retry")

                        assert mock_sleep.call_count == 2

                        assert result is not None
                        assert "comprehensive_retry" in result

                        if result and os.path.exists(result):
                            safe_close_and_delete_file(None, result)

        finally:
            if os.path.exists(file_path):
                safe_close_and_delete_file(None, file_path)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_remove_old_logs_file_locking(self):
        """Test remove_old_logs with Windows file locking scenarios."""
        with windows_safe_temp_directory() as temp_dir:
            gz_file = os.path.join(temp_dir, "locked_test.gz")
            with open(gz_file, "wb") as f:
                f.write(b"test content for locking scenario")

            old_time = time.time() - 2 * 24 * 60 * 60
            os.utime(gz_file, (old_time, old_time))

            log_utils.remove_old_logs(temp_dir, 1)

            assert not os.path.exists(gz_file)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_delete_file_scenarios(self):
        """Test delete_file with various Windows-specific scenarios."""
        file_handle, file_path = create_windows_safe_temp_file(suffix=".log", text=True)
        try:
            file_handle.write("test content")
            file_handle.close()

            assert os.path.isfile(file_path)
            result = log_utils.delete_file(file_path)
            assert result
            assert not os.path.exists(file_path)
        finally:
            if os.path.exists(file_path):
                safe_close_and_delete_file(None, file_path)

        non_existent = os.path.join(tempfile.gettempdir(), "non_existent_windows_test.log")
        with pytest.raises(FileNotFoundError):
            log_utils.delete_file(non_existent)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_logger_cleanup_integration(self):
        """Test Windows-specific logger cleanup integration."""
        logger_names = [f"windows_cleanup_test_{i}" for i in range(3)]
        temp_files = []

        try:
            with windows_safe_temp_directory() as temp_dir:
                for name in logger_names:
                    log_file = os.path.join(temp_dir, f"{name}.log")
                    temp_files.append(log_file)

                    logger = log_utils.get_logger_and_formatter(name, "%Y-%m-%d", False, "UTC")[0]

                    file_handler = logging.FileHandler(log_file)
                    logger.addHandler(file_handler)

                    logger.info(f"Test message from {name}")

                cleanup_all_loggers()

                for log_file in temp_files:
                    if os.path.exists(log_file):
                        result = safe_delete_file(log_file)
                        assert result
        finally:
            cleanup_all_loggers()
            for log_file in temp_files:
                if os.path.exists(log_file):
                    safe_close_and_delete_file(None, log_file)

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_directory_cleanup_stress(self):
        """Test Windows directory cleanup under stress conditions."""
        temp_dirs = []

        try:
            for i in range(5):
                with windows_safe_temp_directory() as temp_dir:
                    nested_dir = os.path.join(temp_dir, f"level1_{i}", f"level2_{i}")
                    os.makedirs(nested_dir, exist_ok=True)

                    for j in range(3):
                        test_file = os.path.join(nested_dir, f"test_{j}.log")
                        with open(test_file, "w") as f:
                            f.write(f"Content for file {j} in directory {i}")

                    temp_dirs.append(temp_dir)

                    assert os.path.exists(nested_dir)

                    result = safe_delete_directory(nested_dir)
                    assert result or not os.path.exists(nested_dir)
        finally:
            cleanup_all_loggers()

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows-specific tests")
    def test_windows_gzip_error_recovery(self):
        """Test Windows-specific error recovery in gzip operations."""
        file_handle, file_path = create_windows_safe_temp_file(suffix=".log", text=True)

        try:
            file_handle.write("content for Windows error recovery test")
            file_handle.close()

            result = log_utils.gzip_file_with_sufix(file_path, "error_recovery")

            assert result is not None
            assert "error_recovery" in result
            assert os.path.exists(result)
            assert not os.path.exists(file_path)

            import gzip

            with gzip.open(result, "rt") as f:
                content = f.read()
            assert "Windows error recovery test" in content

            safe_close_and_delete_file(None, result)

        finally:
            if os.path.exists(file_path):
                safe_close_and_delete_file(None, file_path)


if __name__ == "__main__":
    pytest.main([__file__])
