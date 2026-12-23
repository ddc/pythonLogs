import logging
import threading
import weakref
from . import log_utils
from .settings import get_log_settings
from functools import lru_cache
from typing import Any

_formatter_cache: dict[str, logging.Formatter] = {}
_formatter_cache_lock = threading.Lock()
_max_formatters = get_log_settings().max_formatters


def get_cached_formatter(format_string: str, datefmt: str | None = None) -> logging.Formatter:
    """Get a cached formatter or create and cache a new one."""
    cache_key = f"{format_string}|{datefmt or ''}"

    with _formatter_cache_lock:
        if cache_key in _formatter_cache:
            return _formatter_cache[cache_key]

        if len(_formatter_cache) >= _max_formatters:
            oldest_key = next(iter(_formatter_cache))
            _formatter_cache.pop(oldest_key)

        formatter = logging.Formatter(fmt=format_string, datefmt=datefmt)
        _formatter_cache[cache_key] = formatter
        return formatter


def clear_formatter_cache() -> None:
    """Clear the formatter cache to free memory."""
    with _formatter_cache_lock:
        _formatter_cache.clear()


def set_directory_cache_limit(max_directories: int) -> None:
    """Set the maximum number of directories to cache."""
    log_utils.set_directory_cache_limit(max_directories)


def clear_directory_cache() -> None:
    """Clear the directory cache to free memory."""
    log_utils.clear_directory_cache()


_active_loggers: set[weakref.ReferenceType] = set()
_weak_ref_lock = threading.Lock()


def register_logger_weakref(logger: logging.Logger) -> None:
    """Register a weak reference to a logger for memory tracking."""
    global _active_loggers

    def cleanup_callback(ref):
        with _weak_ref_lock:
            _active_loggers.discard(ref)

    with _weak_ref_lock:
        weak_ref = weakref.ref(logger, cleanup_callback)
        _active_loggers.add(weak_ref)


def get_active_logger_count() -> int:
    """Get the count of currently active loggers."""
    global _active_loggers
    with _weak_ref_lock:
        dead_refs = {ref for ref in _active_loggers if ref() is None}
        _active_loggers -= dead_refs
        return len(_active_loggers)


def get_memory_stats() -> dict[str, Any]:
    """Get memory usage statistics for the logging system."""
    from . import factory

    registered_loggers = factory.LoggerFactory.get_registered_loggers()
    registry_size = len(registered_loggers)

    factory_limits = factory.LoggerFactory.get_memory_limits()

    with _formatter_cache_lock:
        formatter_cache_size = len(_formatter_cache)

    directory_stats = log_utils.get_directory_cache_stats()

    return {
        "registry_size": registry_size,
        "formatter_cache_size": formatter_cache_size,
        "directory_cache_size": directory_stats["cached_directories"],
        "active_logger_count": get_active_logger_count(),
        "max_registry_size": factory_limits["max_loggers"],
        "max_formatter_cache": _max_formatters,
        "max_directory_cache": directory_stats["max_directories"],
    }


def optimize_lru_cache_sizes() -> None:
    """Optimize LRU cache sizes based on typical usage patterns."""

    log_utils.get_timezone_function.cache_clear()
    log_utils.get_timezone_function = lru_cache(maxsize=8)(log_utils.get_timezone_function.__wrapped__)

    log_utils.get_stderr_timezone.cache_clear()
    log_utils.get_stderr_timezone = lru_cache(maxsize=4)(log_utils.get_stderr_timezone.__wrapped__)


def force_garbage_collection() -> dict[str, int | tuple[int, int, int]]:
    """Force garbage collection and return collection statistics."""
    import gc

    clear_formatter_cache()
    clear_directory_cache()

    collected = gc.collect()

    return {
        "objects_collected": collected,
        "garbage_count": len(gc.garbage),
        "reference_cycles": gc.get_count(),
    }
