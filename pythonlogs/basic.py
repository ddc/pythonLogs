import logging
from pythonlogs.core.log_utils import TimezoneFormatter, cleanup_logger_handlers, get_level, value_or_default
from pythonlogs.core.memory_utils import register_logger_weakref
from pythonlogs.core.settings import get_log_settings
from pythonlogs.core.thread_safety import auto_thread_safe


@auto_thread_safe(["init"])
class BasicLogger:
    """Basic logger with context manager support for automatic resource cleanup."""

    def __init__(
        self,
        level: str | None = None,
        name: str | None = None,
        encoding: str | None = None,
        datefmt: str | None = None,
        timezone: str | None = None,
        showlocation: bool | None = None,
    ):
        _settings = get_log_settings()
        self.level = get_level(value_or_default(level, _settings.level))
        self.appname = value_or_default(name, _settings.appname)
        self.encoding = value_or_default(encoding, _settings.encoding)
        self.datefmt = value_or_default(datefmt, _settings.date_format)
        self.timezone = value_or_default(timezone, _settings.timezone)
        self.showlocation = value_or_default(showlocation, _settings.show_location)
        self.logger = None

    def init(self):
        logger = logging.getLogger(self.appname)
        if logger.level != self.level:
            logger.setLevel(self.level)

        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = TimezoneFormatter(self.showlocation, self.appname, self.timezone, self.datefmt)
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        self.logger = logger
        register_logger_weakref(logger)
        return logger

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
