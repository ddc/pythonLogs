import errno
import gzip
import logging
import logging.handlers
import os
import shutil
import sys
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from pythonlogs.core.constants import DEFAULT_FILE_MODE, LEVEL_MAP, OFFSET_CACHE_SECONDS
from typing import Any, cast
from zoneinfo import ZoneInfo


class RotatingLogMixin:
    """Mixin providing common rotating logger functionality with context manager support."""

    logger: logging.Logger | None

    def init(self) -> logging.Logger:
        raise NotImplementedError

    def __enter__(self):
        """Context manager entry."""
        if not hasattr(self, "logger") or self.logger is None:
            self.init()
        return self.logger

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit with automatic cleanup."""
        if hasattr(self, "logger"):
            cleanup_logger_handlers(self.logger)

    @staticmethod
    def cleanup_logger(logger: logging.Logger) -> None:
        """Static method for cleaning up logger resources."""
        cleanup_logger_handlers(logger)


_checked_directories: set[str] = set()
_directory_lock = threading.Lock()
_max_cached_directories = 500


def value_or_default(value: Any, default: Any) -> Any:
    """Return the value unless it is None or empty text or list."""
    return default if value is None or value in ("", [], ()) else value


def get_stream_handler(
    level: int,
    formatter: logging.Formatter,
) -> logging.StreamHandler:
    stream_hdlr = logging.StreamHandler()
    stream_hdlr.setFormatter(formatter)
    if stream_hdlr.level != level:
        stream_hdlr.setLevel(level)
    return stream_hdlr


def get_logger_and_formatter(
    name: str,
    datefmt: str,
    show_location: bool,
    timezone_: str,
) -> tuple[logging.Logger, logging.Formatter]:
    logger = logging.getLogger(name)

    handlers_to_remove = list(logger.handlers)
    for handler in handlers_to_remove:
        try:
            handler.close()
        except (OSError, ValueError):
            pass
        finally:
            logger.removeHandler(handler)

    return logger, TimezoneFormatter(show_location, name, timezone_, datefmt)


def check_filename_instance(filenames: Any) -> None:
    if not isinstance(filenames, (list, tuple)):
        err_msg = f"Unable to parse filenames. Filename instance is not list or tuple. | {filenames}"
        write_stderr(err_msg)
        raise TypeError(err_msg)


def check_directory_permissions(directory_path: str) -> None:
    if directory_path in _checked_directories and os.path.isdir(directory_path):
        return

    with _directory_lock:
        if directory_path in _checked_directories and os.path.isdir(directory_path):
            return

        path_obj = Path(directory_path)

        if path_obj.exists():
            if not os.access(directory_path, os.W_OK | os.X_OK):
                err_msg = f"Unable to access directory | {directory_path}"
                write_stderr(err_msg)
                raise PermissionError(err_msg)
        else:
            try:
                path_obj.mkdir(mode=DEFAULT_FILE_MODE, parents=True, exist_ok=True)
            except PermissionError as e:
                err_msg = f"Unable to create directory | {directory_path}"
                write_stderr(f"{err_msg} | {type(e).__name__}: {e}")
                raise PermissionError(err_msg) from e

        if len(_checked_directories) >= _max_cached_directories:
            _checked_directories.pop()
        _checked_directories.add(directory_path)


def remove_old_logs(logs_dir: str, days_to_keep: int) -> None:
    if days_to_keep <= 0:
        return

    cutoff_time = datetime.now() - timedelta(days=days_to_keep)

    try:
        for file_path in Path(logs_dir).glob("*.gz"):
            try:
                if file_path.stat().st_mtime < cutoff_time.timestamp():
                    file_path.unlink()
            except OSError as e:
                write_stderr(f"Unable to delete old log | {file_path} | {type(e).__name__}: {e}")
    except OSError as e:
        write_stderr(f"Unable to scan directory for old logs | {logs_dir} | {type(e).__name__}: {e}")


def delete_file(path: str) -> bool:
    """Remove the given file and returns True if the file was successfully removed"""
    path_obj = Path(path)

    try:
        if path_obj.is_file():
            path_obj.unlink()
        elif path_obj.is_dir():
            shutil.rmtree(path_obj)
        elif path_obj.exists():
            path_obj.unlink()
        else:
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), path)
    except OSError as e:
        write_stderr(f"{type(e).__name__}: {e}")
        raise e
    return True


def is_older_than_x_days(path: str, days: int) -> bool:
    """Check if a file or directory is older than the specified number of days"""
    path_obj = Path(path)

    if not path_obj.exists():
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), path)

    try:
        if int(days) == 0:
            cutoff_time = datetime.now()
        else:
            cutoff_time = datetime.now() - timedelta(days=int(days))
    except ValueError as e:
        write_stderr(f"{type(e).__name__}: {e}")
        raise e

    file_time = datetime.fromtimestamp(path_obj.stat().st_mtime)
    return file_time < cutoff_time


@lru_cache(maxsize=1)
def get_stderr_timezone():
    timezone_name = os.getenv("LOG_TIMEZONE", "UTC")
    if timezone_name.lower() == "localtime":
        return None
    try:
        return ZoneInfo(timezone_name)
    except (KeyError, ValueError):
        return None


def write_stderr(msg: str) -> None:
    """Write msg to stderr with optimized timezone handling"""
    try:
        tz = get_stderr_timezone()
        if tz is None:
            dt = datetime.now()
        else:
            dt = datetime.now(UTC).astimezone(tz)
        dt_timezone = dt.strftime("%Y-%m-%dT%H:%M:%S.%f%z")
        sys.stderr.write(f"[{dt_timezone}]:[ERROR]:{msg}\n")
    except (OSError, ValueError, KeyError):
        sys.stderr.write(f"[{datetime.now().isoformat()}]:[ERROR]:{msg}\n")


def get_level(level: object) -> int:
    """Get logging level using enum values"""
    if not isinstance(level, str):
        write_stderr(f"Unable to get log level. Setting default level to: 'INFO' ({logging.INFO})")
        return logging.INFO

    return LEVEL_MAP.get(level.lower(), logging.INFO)


def get_log_path(directory: str, filename: str) -> str:
    """Get log file path with optimized validation"""
    log_file_path = str(Path(directory) / filename)

    check_directory_permissions(directory)

    if not os.access(directory, os.W_OK):
        err_message = f"Unable to write to log directory | {directory}"
        write_stderr(err_message)
        raise PermissionError(err_message)

    return log_file_path


@lru_cache(maxsize=32)
def _get_zone(timezone_: str) -> ZoneInfo | None:
    """Get the ZoneInfo for a timezone name, or None when localtime applies."""
    name = timezone_.lower()
    if name == "localtime":
        return None
    try:
        return ZoneInfo("UTC" if name == "utc" else timezone_)
    except (KeyError, ValueError):
        return None


@lru_cache(maxsize=64)
def _get_zone_offset(zone: ZoneInfo, seconds: int) -> str:
    """Get the UTC offset of a zone at the given timestamp."""
    return datetime.fromtimestamp(seconds, tz=zone).strftime("%z")


def get_timezone_offset_at(timezone_: str, seconds: float | int) -> str:
    """Get the UTC offset in effect for a timezone at the given timestamp."""
    zone = _get_zone(timezone_)
    if zone is None:
        return time.strftime("%z", time.localtime(seconds))
    return _get_zone_offset(zone, int(seconds // OFFSET_CACHE_SECONDS) * OFFSET_CACHE_SECONDS)


def get_format(show_location: bool, name: str, utc_offset: str) -> str:
    """Get log format string with the given timezone offset"""
    _debug_fmt = ""
    _logger_name = ""

    if name:
        _logger_name = f"[{name}]:"

    if show_location:
        _debug_fmt = "[%(filename)s:%(funcName)s:%(lineno)d]:"

    return f"[%(asctime)s.%(msecs)03d{utc_offset}]:[%(levelname)s]:{_logger_name}{_debug_fmt}%(message)s"


def gzip_file_with_sufix(file_path: str, sufix: str) -> str | None:
    """gzip file with improved error handling and performance"""
    path_obj = Path(file_path)

    if not path_obj.is_file():
        return None

    renamed_dst = path_obj.with_name(f"{path_obj.stem}_{sufix}{path_obj.suffix}.gz")

    max_retries = 3 if sys.platform == "win32" else 1
    retry_delay = 0.1

    for attempt in range(max_retries):
        try:
            with open(file_path, "rb") as fin:
                with gzip.open(renamed_dst, "wb", compresslevel=6) as fout:
                    shutil.copyfileobj(fin, cast(Any, fout), length=64 * 1024)
            break
        except PermissionError as e:
            if attempt < max_retries - 1 and sys.platform == "win32":
                time.sleep(retry_delay)
                continue
            write_stderr(f"Unable to gzip log file | {file_path} | {type(e).__name__}: {e}")
            raise e
        except OSError as e:
            write_stderr(f"Unable to gzip log file | {file_path} | {type(e).__name__}: {e}")
            raise e

    try:
        path_obj.unlink()
    except OSError as e:
        write_stderr(f"Unable to delete source log file | {file_path} | {type(e).__name__}: {e}")
        raise e

    return str(renamed_dst)


@lru_cache(maxsize=32)
def get_timezone_function(time_zone: str) -> Callable:
    """Get timezone function with caching and fallback for missing timezone data"""
    match time_zone.lower():
        case "utc":
            try:
                ZoneInfo("UTC")
                return time.gmtime
            except (KeyError, ValueError):
                return time.localtime
        case "localtime":
            return time.localtime
        case _:
            try:
                tz = ZoneInfo(time_zone)
                return lambda seconds: datetime.fromtimestamp(int(seconds), tz=tz).timetuple()
            except (KeyError, ValueError):
                return time.localtime


class TimezoneFormatter(logging.Formatter):
    """Formatter that prints the UTC offset in effect when each record was created."""

    def __init__(self, show_location: bool, name: str, timezone_: str, datefmt: str | None = None) -> None:
        offset = get_timezone_offset_at(timezone_, time.time())
        super().__init__(get_format(show_location, name, offset), datefmt=datefmt)
        self.converter = get_timezone_function(timezone_)
        self._show_location = show_location
        self._name = name
        self._timezone = timezone_
        self._offset_styles: dict[str, logging.PercentStyle] = {}
        self._last_time: tuple[float | int, str, str] | None = None

    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:
        """Format the creation time, reusing the text within the same second."""
        if not datefmt:
            return super().formatTime(record, datefmt)
        second = record.created // 1
        last = self._last_time
        if last is not None and last[0] == second and last[1] == datefmt:
            return last[2]
        text = super().formatTime(record, datefmt)
        self._last_time = (second, datefmt, text)
        return text

    def formatMessage(self, record: logging.LogRecord) -> str:
        """Format the record with the offset matching its creation time."""
        offset = get_timezone_offset_at(self._timezone, record.created)
        style = self._offset_styles.get(offset)
        if style is None:
            style = logging.PercentStyle(get_format(self._show_location, self._name, offset))
            self._offset_styles[offset] = style
        return style.format(record)


def cleanup_logger_handlers(logger: logging.Logger | None) -> None:
    """Clean up logger resources by closing all handlers."""
    if logger is None:
        return

    handlers_to_remove = list(logger.handlers)
    for handler in handlers_to_remove:
        try:
            handler.close()
        except (OSError, ValueError):
            pass
        finally:
            logger.removeHandler(handler)


def set_directory_cache_limit(max_directories: int) -> None:
    """Set the maximum number of directories to cache."""
    global _max_cached_directories

    with _directory_lock:
        _max_cached_directories = max_directories
        while len(_checked_directories) > max_directories:
            _checked_directories.pop()


def clear_directory_cache() -> None:
    """Clear the directory cache to free memory."""
    with _directory_lock:
        _checked_directories.clear()


def get_directory_cache_stats() -> dict:
    """Get statistics about the directory cache."""
    with _directory_lock:
        return {
            "cached_directories": len(_checked_directories),
            "max_directories": _max_cached_directories,
            "directories": list[str](_checked_directories),
        }
