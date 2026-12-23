import logging
from enum import StrEnum
from typing import Final

MB_TO_BYTES: Final = 1024 * 1024
DEFAULT_FILE_MODE: Final = 0o755
DEFAULT_BACKUP_COUNT: Final = 30

DEFAULT_DATE_FORMAT: Final = "%Y-%m-%dT%H:%M:%S"
DEFAULT_ROTATE_SUFFIX: Final = "%Y%m%d"

DEFAULT_ENCODING: Final = "UTF-8"

DEFAULT_TIMEZONE: Final = "UTC"
OFFSET_CACHE_SECONDS: Final = 60


class LogLevel(StrEnum):
    """Log levels"""

    CRITICAL = "CRITICAL"
    CRIT = "CRIT"
    ERROR = "ERROR"
    WARNING = "WARNING"
    WARN = "WARN"
    INFO = "INFO"
    DEBUG = "DEBUG"


class RotateWhen(StrEnum):
    """Rotation timing options for TimedLogger"""

    MIDNIGHT = "midnight"
    MONDAY = "W0"
    TUESDAY = "W1"
    WEDNESDAY = "W2"
    THURSDAY = "W3"
    FRIDAY = "W4"
    SATURDAY = "W5"
    SUNDAY = "W6"
    HOURLY = "H"
    DAILY = "D"


LEVEL_MAP: Final = {
    LogLevel.DEBUG.value.lower(): logging.DEBUG,
    LogLevel.WARNING.value.lower(): logging.WARNING,
    LogLevel.WARN.value.lower(): logging.WARNING,
    LogLevel.ERROR.value.lower(): logging.ERROR,
    LogLevel.CRITICAL.value.lower(): logging.CRITICAL,
    LogLevel.CRIT.value.lower(): logging.CRITICAL,
    LogLevel.INFO.value.lower(): logging.INFO,
}
