import os
from dataclasses import dataclass, fields
from dotenv import dotenv_values, load_dotenv
from functools import lru_cache
from pythonlogs.core.constants import (
    DEFAULT_BACKUP_COUNT,
    DEFAULT_DATE_FORMAT,
    DEFAULT_ENCODING,
    DEFAULT_ROTATE_SUFFIX,
    DEFAULT_TIMEZONE,
    LogLevel,
    RotateWhen,
)
from typing import Any, Final

_dotenv_loaded = False


def _ensure_dotenv_loaded() -> None:
    """Ensure dotenv is loaded only once."""
    global _dotenv_loaded
    if not _dotenv_loaded:
        load_dotenv()
        _dotenv_loaded = True


BOOL_VALUES: Final = {
    **dict.fromkeys(("1", "true", "yes", "y", "on"), True),
    **dict.fromkeys(("0", "false", "no", "n", "off"), False),
}


def _convert(name: str, kind: Any, value: Any) -> Any:
    """Convert a setting to its declared type."""
    if isinstance(value, kind):
        return value
    try:
        if not isinstance(value, str):
            raise ValueError(f"expected {kind.__name__}")
        if kind is bool:
            return BOOL_VALUES[value.lower()]
        return kind(value)
    except (KeyError, ValueError) as err:
        raise ValueError(f"Invalid value for LOG_{name.upper()}: {value!r}") from err


@dataclass(init=False)
class LogSettings:
    """If any ENV variable is omitted, it falls back to default values here"""

    level: LogLevel = LogLevel.INFO
    timezone: str = DEFAULT_TIMEZONE
    encoding: str = DEFAULT_ENCODING
    appname: str = "app"
    filename: str = "app.log"
    directory: str = "./logs"
    days_to_keep: int = DEFAULT_BACKUP_COUNT
    date_format: str = DEFAULT_DATE_FORMAT
    stream_handler: bool = True
    show_location: bool = False

    max_loggers: int = 100
    max_formatters: int = 50
    logger_ttl_seconds: int = 3600

    max_file_size_mb: int = 10

    rotate_when: RotateWhen = RotateWhen.MIDNIGHT
    rotate_file_sufix: str = DEFAULT_ROTATE_SUFFIX

    def __init__(self, **values: Any) -> None:
        """Read each setting from the arguments, environment, .env file or default."""
        env = {k.lower(): v for k, v in {**dotenv_values(".env"), **os.environ}.items() if v is not None}
        for field in fields(self):
            value = values.pop(field.name, env.get(f"log_{field.name}", field.default))
            setattr(self, field.name, _convert(field.name, field.type, value))
        if values:
            raise TypeError(f"Unknown settings: {', '.join(values)}")


@lru_cache(maxsize=1)
def get_log_settings() -> LogSettings:
    """Get cached log settings instance to avoid repeated instantiation."""
    _ensure_dotenv_loaded()
    return LogSettings()


def clear_settings_cache(reload_env: bool = True) -> None:
    """Clear log settings cache. Next call to get_log_settings() will create fresh instance."""
    global _dotenv_loaded
    get_log_settings.cache_clear()
    if reload_env:
        _dotenv_loaded = False
