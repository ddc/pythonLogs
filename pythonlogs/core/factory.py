import atexit
import dataclasses
import logging
import threading
import time
from dataclasses import dataclass
from enum import StrEnum
from pythonlogs import basic, size, timed
from pythonlogs.core.constants import LogLevel, RotateWhen
from pythonlogs.core.log_utils import cleanup_logger_handlers, value_or_default
from pythonlogs.core.settings import get_log_settings


@dataclass
class LoggerConfig:
    """Configuration class to group logger parameters"""

    level: LogLevel | str | None = None
    name: str | None = None
    directory: str | None = None
    filenames: list | tuple | None = None
    encoding: str | None = None
    datefmt: str | None = None
    timezone: str | None = None
    streamhandler: bool | None = None
    showlocation: bool | None = None
    maxmbytes: int | None = None
    when: RotateWhen | str | None = None
    sufix: str | None = None
    daystokeep: int | None = None


class LoggerType(StrEnum):
    """Available logger types"""

    BASIC = "basic"
    SIZE_ROTATING = "size_rotating"
    TIMED_ROTATING = "timed_rotating"


class LoggerFactory:
    """Factory for creating different types of loggers with optimized instantiation and memory management"""

    _logger_registry: dict[str, tuple[logging.Logger, float]] = {}
    _registry_lock = threading.RLock()
    _max_loggers = 100
    _logger_ttl = 3600
    _initialized = False
    _atexit_registered = False

    @classmethod
    def _ensure_initialized(cls) -> None:
        """Ensure memory limits are initialized from settings on first use."""
        if not cls._initialized:
            settings = get_log_settings()
            cls._max_loggers = settings.max_loggers
            cls._logger_ttl = settings.logger_ttl_seconds
            cls._initialized = True

        if not cls._atexit_registered:
            atexit.register(cls._atexit_cleanup)
            cls._atexit_registered = True

    @classmethod
    def get_or_create_logger(
        cls,
        logger_type: LoggerType | str,
        name: str | None = None,
        **kwargs,
    ) -> logging.Logger:
        """Get an existing logger from registry or create a new one."""
        if name is None:
            name = get_log_settings().appname

        with cls._registry_lock:
            cls._ensure_initialized()

            cls._cleanup_expired_loggers()

            if name in cls._logger_registry:
                logger, _ = cls._logger_registry[name]
                cls._logger_registry[name] = (logger, time.time())
                return logger

            cls._enforce_size_limit()

            logger = cls.create_logger(logger_type, name=name, **kwargs)
            cls._logger_registry[name] = (logger, time.time())
            return logger

    @classmethod
    def clear_registry(cls) -> None:
        """Clear the logger registry with proper resource cleanup."""
        with cls._registry_lock:
            for logger, _ in cls._logger_registry.values():
                cls._cleanup_logger(logger)
            cls._logger_registry.clear()

    @classmethod
    def _cleanup_expired_loggers(cls) -> None:
        """Remove expired loggers from registry based on TTL."""
        current_time = time.time()
        expired_keys = []

        for name, (logger, timestamp) in cls._logger_registry.items():
            if current_time - timestamp > cls._logger_ttl:
                expired_keys.append(name)
                cls._cleanup_logger(logger)

        for key in expired_keys:
            cls._logger_registry.pop(key, None)

    @classmethod
    def _enforce_size_limit(cls) -> None:
        """Enforce maximum registry size by removing the oldest entries (LRU eviction)."""
        if cls._max_loggers <= 0:
            cls.clear_registry()
            return

        if len(cls._logger_registry) >= cls._max_loggers:
            sorted_entries = sorted(cls._logger_registry.items(), key=lambda x: x[1][1])
            entries_to_remove = len(sorted_entries) - cls._max_loggers + 1

            for i in range(min(entries_to_remove, len(sorted_entries))):
                name, (logger, _) = sorted_entries[i]
                cls._cleanup_logger(logger)
                cls._logger_registry.pop(name, None)

    @classmethod
    def set_memory_limits(cls, max_loggers: int = 100, ttl_seconds: int = 3600) -> None:
        """Configure memory management limits for the logger registry at runtime."""
        with cls._registry_lock:
            cls._max_loggers = max_loggers
            cls._logger_ttl = ttl_seconds
            cls._initialized = True
            cls._cleanup_expired_loggers()
            cls._enforce_size_limit()

    @classmethod
    def _atexit_cleanup(cls) -> None:
        """Cleanup function registered with atexit to ensure proper resource cleanup."""
        try:
            cls.clear_registry()
        except (OSError, ValueError, RuntimeError):
            pass

    @staticmethod
    def _cleanup_logger(logger: logging.Logger) -> None:
        """Clean up logger resources by closing all handlers."""
        cleanup_logger_handlers(logger)

    @classmethod
    def shutdown_logger(cls, name: str) -> bool:
        """Shutdown and remove a specific logger from registry."""
        with cls._registry_lock:
            if name in cls._logger_registry:
                logger, _ = cls._logger_registry.pop(name)
                cls._cleanup_logger(logger)
                return True
            return False

    @classmethod
    def get_registered_loggers(cls) -> dict[str, logging.Logger]:
        """Get all registered loggers. Returns a copy of the registry."""
        with cls._registry_lock:
            return {name: logger for name, (logger, _) in cls._logger_registry.items()}

    @classmethod
    def get_memory_limits(cls) -> dict[str, int]:
        """Get current memory management limits."""
        with cls._registry_lock:
            return {"max_loggers": cls._max_loggers, "ttl_seconds": cls._logger_ttl}

    _LOGGER_IMPL = {
        LoggerType.BASIC: (
            basic.BasicLogger,
            {"level", "name", "encoding", "datefmt", "timezone", "showlocation"},
        ),
        LoggerType.SIZE_ROTATING: (
            size.SizeLogger,
            {
                "level",
                "name",
                "directory",
                "filenames",
                "maxmbytes",
                "daystokeep",
                "encoding",
                "datefmt",
                "timezone",
                "streamhandler",
                "showlocation",
            },
        ),
        LoggerType.TIMED_ROTATING: (
            timed.TimedLogger,
            {
                "level",
                "name",
                "directory",
                "filenames",
                "when",
                "sufix",
                "daystokeep",
                "encoding",
                "datefmt",
                "timezone",
                "streamhandler",
                "showlocation",
            },
        ),
    }

    @staticmethod
    def create_logger(logger_type: LoggerType | str, config: LoggerConfig | None = None, **kwargs) -> logging.Logger:
        """Factory method to create loggers based on type."""
        if isinstance(logger_type, str):
            try:
                logger_type = LoggerType(logger_type.lower())
            except ValueError as err:
                raise ValueError(
                    f"Invalid logger type: {logger_type}. Valid types: {[t.value for t in LoggerType]}"
                ) from err

        if config is None:
            config = LoggerConfig()
        merged = {f.name: kwargs.get(f.name, getattr(config, f.name)) for f in dataclasses.fields(LoggerConfig)}

        if isinstance(merged.get("level"), LogLevel):
            merged["level"] = merged["level"].value
        if isinstance(merged.get("when"), RotateWhen):
            merged["when"] = merged["when"].value

        impl_class, valid_fields = LoggerFactory._LOGGER_IMPL[logger_type]
        logger_kwargs = {k: v for k, v in merged.items() if k in valid_fields}
        return impl_class(**logger_kwargs).init()


class _LoggerMixin:
    """Mixin providing common logger wrapper functionality with context manager support."""

    _logger: logging.Logger

    def __getattr__(self, name: str):
        """Delegate attribute access to the underlying logger."""
        return getattr(self._logger, name)

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit with automatic cleanup."""
        cleanup_logger_handlers(self._logger)
        return False


class BasicLogger(_LoggerMixin):
    """Basic logger wrapper that acts like logging.Logger with context manager support."""

    def __init__(
        self,
        level: LogLevel | str | None = None,
        name: str | None = None,
        encoding: str | None = None,
        datefmt: str | None = None,
        timezone: str | None = None,
        showlocation: bool | None = None,
    ):
        self._logger = LoggerFactory.create_logger(
            LoggerType.BASIC,
            level=level,
            name=name,
            encoding=encoding,
            datefmt=datefmt,
            timezone=timezone,
            showlocation=showlocation,
        )
        self._name = value_or_default(name, get_log_settings().appname)


class SizeLogger(_LoggerMixin):
    """Size-based rotating logger wrapper that acts like logging.Logger with context manager support."""

    def __init__(
        self,
        level: LogLevel | str | None = None,
        name: str | None = None,
        directory: str | None = None,
        filenames: list | tuple | None = None,
        maxmbytes: int | None = None,
        daystokeep: int | None = None,
        encoding: str | None = None,
        datefmt: str | None = None,
        timezone: str | None = None,
        streamhandler: bool | None = None,
        showlocation: bool | None = None,
    ):
        self._logger = LoggerFactory.create_logger(
            LoggerType.SIZE_ROTATING,
            level=level,
            name=name,
            directory=directory,
            filenames=filenames,
            maxmbytes=maxmbytes,
            daystokeep=daystokeep,
            encoding=encoding,
            datefmt=datefmt,
            timezone=timezone,
            streamhandler=streamhandler,
            showlocation=showlocation,
        )
        self._name = value_or_default(name, get_log_settings().appname)


class TimedLogger(_LoggerMixin):
    """Time-based rotating logger wrapper that acts like logging.Logger with context manager support."""

    def __init__(
        self,
        level: LogLevel | str | None = None,
        name: str | None = None,
        directory: str | None = None,
        filenames: list | tuple | None = None,
        when: RotateWhen | str | None = None,
        sufix: str | None = None,
        daystokeep: int | None = None,
        encoding: str | None = None,
        datefmt: str | None = None,
        timezone: str | None = None,
        streamhandler: bool | None = None,
        showlocation: bool | None = None,
    ):
        self._logger = LoggerFactory.create_logger(
            LoggerType.TIMED_ROTATING,
            level=level,
            name=name,
            directory=directory,
            filenames=filenames,
            when=when,
            sufix=sufix,
            daystokeep=daystokeep,
            encoding=encoding,
            datefmt=datefmt,
            timezone=timezone,
            streamhandler=streamhandler,
            showlocation=showlocation,
        )
        self._name = value_or_default(name, get_log_settings().appname)


def clear_logger_registry() -> None:
    """Clear the logger registry with proper cleanup."""
    LoggerFactory.clear_registry()


def shutdown_logger(name: str) -> bool:
    """Shut down a specific logger."""
    return LoggerFactory.shutdown_logger(name)


def get_registered_loggers() -> dict[str, logging.Logger]:
    """Get all registered loggers."""
    return LoggerFactory.get_registered_loggers()
