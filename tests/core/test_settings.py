"""Tests for settings module."""

import os
import pytest
from pythonlogs.core.constants import (
    DEFAULT_BACKUP_COUNT,
    DEFAULT_DATE_FORMAT,
    DEFAULT_ENCODING,
    DEFAULT_ROTATE_SUFFIX,
    DEFAULT_TIMEZONE,
    LogLevel,
    RotateWhen,
)
from pythonlogs.core.settings import (
    LogSettings,
    clear_settings_cache,
    get_log_settings,
)
from unittest.mock import patch


class TestLogSettings:
    """Test LogSettings class."""

    def test_default_values(self):
        """Test that LogSettings has correct default values when no env vars set."""
        saved_env = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("LOG_")}
        try:
            settings = LogSettings()

            assert settings.level.value == "INFO"
            assert settings.timezone == DEFAULT_TIMEZONE
            assert settings.encoding == DEFAULT_ENCODING
            assert settings.appname == "app"
            assert settings.filename == "app.log"
            assert settings.directory == "./logs"
            assert settings.days_to_keep == DEFAULT_BACKUP_COUNT
            assert settings.date_format == DEFAULT_DATE_FORMAT
            assert settings.stream_handler is True
            assert settings.show_location is False
            assert settings.max_loggers == 100
            assert settings.max_formatters == 50
            assert settings.logger_ttl_seconds == 3600
            assert settings.max_file_size_mb == 10
            assert settings.rotate_when.value == "midnight"
            assert settings.rotate_file_sufix == DEFAULT_ROTATE_SUFFIX
        finally:
            os.environ.update(saved_env)

    def test_env_prefix(self):
        """Test that settings use LOG_ prefix for environment variables."""
        with patch.dict(os.environ, {"LOG_APPNAME": "test_app", "LOG_TIMEZONE": "UTC"}):
            clear_settings_cache()
            settings = get_log_settings()

            assert settings.appname == "test_app"
            assert settings.timezone == "UTC"

        clear_settings_cache()

    def test_custom_values(self):
        """Test LogSettings with custom values."""
        from pythonlogs.core.constants import LogLevel

        settings = LogSettings(
            level=LogLevel.DEBUG,
            timezone="UTC",
            appname="custom_app",
            max_loggers=50,
            max_formatters=25,
        )

        assert settings.level == LogLevel.DEBUG
        assert settings.timezone == "UTC"
        assert settings.appname == "custom_app"
        assert settings.max_loggers == 50
        assert settings.max_formatters == 25

    def test_max_formatters_env_var(self):
        """Test that LOG_MAX_FORMATTERS env var overrides default."""
        with patch.dict(os.environ, {"LOG_MAX_FORMATTERS": "75"}):
            settings = LogSettings()
            assert settings.max_formatters == 75


class TestLogSettingsValues:
    """Test LogSettings reads and validates its values."""

    @pytest.fixture(autouse=True)
    def _isolated_env(self, monkeypatch, tmp_path):
        for key in [k for k in os.environ if k.upper().startswith("LOG_")]:
            monkeypatch.delenv(key)
        monkeypatch.chdir(tmp_path)

    @pytest.mark.parametrize("text", ["true", "True", "1", "yes", "on"])
    def test_true_values(self, monkeypatch, text):
        monkeypatch.setenv("LOG_SHOW_LOCATION", text)
        assert LogSettings().show_location is True

    @pytest.mark.parametrize("text", ["false", "False", "0", "no", "off"])
    def test_false_values(self, monkeypatch, text):
        monkeypatch.setenv("LOG_STREAM_HANDLER", text)
        assert LogSettings().stream_handler is False

    def test_enum_values(self, monkeypatch):
        monkeypatch.setenv("LOG_LEVEL", "DEBUG")
        monkeypatch.setenv("LOG_ROTATE_WHEN", "W3")
        settings = LogSettings()
        assert settings.level is LogLevel.DEBUG
        assert settings.rotate_when is RotateWhen.THURSDAY

    def test_integer_value(self, monkeypatch):
        monkeypatch.setenv("LOG_DAYS_TO_KEEP", "7")
        assert LogSettings().days_to_keep == 7

    @pytest.mark.parametrize(
        ("key", "text"),
        [
            ("LOG_DAYS_TO_KEEP", "7.0"),
            ("LOG_DAYS_TO_KEEP", "abc"),
            ("LOG_DAYS_TO_KEEP", ""),
            ("LOG_STREAM_HANDLER", "maybe"),
            ("LOG_STREAM_HANDLER", "t"),
            ("LOG_STREAM_HANDLER", "f"),
            ("LOG_LEVEL", "nope"),
        ],
    )
    def test_invalid_value_names_the_variable(self, monkeypatch, key, text):
        monkeypatch.setenv(key, text)
        with pytest.raises(ValueError, match=f"Invalid value for {key}"):
            LogSettings()

    @pytest.mark.parametrize(
        "values", [{"days_to_keep": 7.0}, {"days_to_keep": 7.5}, {"stream_handler": 2}, {"timezone": 5}]
    )
    def test_wrong_argument_type_is_rejected(self, values):
        with pytest.raises(ValueError, match="Invalid value for LOG_"):
            LogSettings(**values)

    def test_unknown_argument_is_rejected(self):
        with pytest.raises(TypeError, match="nope"):
            LogSettings(nope=1)

    def test_variable_names_are_case_insensitive(self, monkeypatch):
        monkeypatch.setenv("log_appname", "lower")
        assert LogSettings().appname == "lower"

    def test_dotenv_file_in_working_directory(self, tmp_path):
        (tmp_path / ".env").write_text("LOG_APPNAME=from_file\nLOG_OTHER=1\nLOG_TIMEZONE\n")
        settings = LogSettings()
        assert settings.appname == "from_file"
        assert settings.timezone == DEFAULT_TIMEZONE

    def test_environment_wins_over_dotenv_file(self, monkeypatch, tmp_path):
        (tmp_path / ".env").write_text("LOG_APPNAME=from_file\n")
        monkeypatch.setenv("LOG_APPNAME", "from_env")
        assert LogSettings().appname == "from_env"

    def test_argument_wins_over_environment(self, monkeypatch):
        monkeypatch.setenv("LOG_APPNAME", "from_env")
        assert LogSettings(appname="from_argument").appname == "from_argument"


class TestGetLogSettings:
    """Test get_log_settings function."""

    def setup_method(self):
        """Clear cache before each test."""
        clear_settings_cache()

    def teardown_method(self):
        """Clear cache after each test."""
        clear_settings_cache()

    def test_returns_log_settings_instance(self):
        """Test that get_log_settings returns LogSettings instance."""
        settings = get_log_settings()
        assert isinstance(settings, LogSettings)

    def test_caches_settings(self):
        """Test that get_log_settings returns cached instance."""
        settings1 = get_log_settings()
        settings2 = get_log_settings()

        assert settings1 is settings2

    def test_cache_info(self):
        """Test that lru_cache is working."""
        get_log_settings()
        cache_info = get_log_settings.cache_info()
        assert cache_info.hits == 0
        assert cache_info.misses == 1

        get_log_settings()
        cache_info = get_log_settings.cache_info()
        assert cache_info.hits == 1
        assert cache_info.misses == 1


class TestClearSettingsCache:
    """Test clear_settings_cache function."""

    def setup_method(self):
        """Clear cache before each test."""
        clear_settings_cache()

    def teardown_method(self):
        """Clear cache after each test."""
        clear_settings_cache()

    def test_clears_cache(self):
        """Test that clear_settings_cache clears the lru_cache."""
        settings1 = get_log_settings()
        cache_info = get_log_settings.cache_info()
        assert cache_info.misses == 1

        clear_settings_cache()
        cache_info = get_log_settings.cache_info()
        assert cache_info.hits == 0
        assert cache_info.misses == 0

        settings2 = get_log_settings()
        cache_info = get_log_settings.cache_info()
        assert cache_info.misses == 1

        assert settings1 is not settings2

    def test_reloads_env_by_default(self):
        """Test that clear_settings_cache resets dotenv flag by default."""
        import pythonlogs.core.settings as settings_module

        get_log_settings()
        assert settings_module._dotenv_loaded is True

        clear_settings_cache()
        assert settings_module._dotenv_loaded is False

    def test_keeps_env_when_reload_false(self):
        """Test that clear_settings_cache keeps dotenv flag when reload_env=False."""
        import pythonlogs.core.settings as settings_module

        get_log_settings()
        assert settings_module._dotenv_loaded is True

        clear_settings_cache(reload_env=False)
        assert settings_module._dotenv_loaded is True

    def test_new_settings_after_env_change(self):
        """Test that settings reflect env changes after cache clear."""
        settings1 = get_log_settings()
        original_appname = settings1.appname

        with patch.dict(os.environ, {"LOG_APPNAME": "changed_app"}):
            clear_settings_cache()
            settings2 = get_log_settings()

            assert settings2.appname == "changed_app"
            assert settings2.appname != original_appname

        clear_settings_cache()


class TestPublicExports:
    """Test that clear_settings_cache and get_log_settings are exported from main module."""

    def test_clear_settings_cache_import_from_main_module(self):
        """Test that clear_settings_cache can be imported from pythonlogs."""
        from pythonlogs import clear_settings_cache as exported_func
        from pythonlogs.core.settings import clear_settings_cache as original_func

        assert exported_func is original_func

    def test_clear_settings_cache_in_all(self):
        """Test that clear_settings_cache is in __all__."""
        import pythonlogs

        assert "clear_settings_cache" in pythonlogs.__all__

    def test_get_log_settings_import_from_main_module(self):
        """Test that get_log_settings can be imported from pythonlogs."""
        from pythonlogs import get_log_settings as exported_func
        from pythonlogs.core.settings import get_log_settings as original_func

        assert exported_func is original_func

    def test_get_log_settings_in_all(self):
        """Test that get_log_settings is in __all__."""
        import pythonlogs

        assert "get_log_settings" in pythonlogs.__all__
