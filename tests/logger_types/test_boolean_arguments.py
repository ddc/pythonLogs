import logging
import pytest
from pythonlogs import BasicLogger, SizeLogger, TimedLogger, clear_settings_cache

CASES = [
    (None, "true", True),
    (None, "false", False),
    (True, "false", True),
    (False, "true", False),
]


@pytest.fixture
def make_logger(monkeypatch, tmp_path):
    """Return a factory that builds a logger under given settings and closes it."""
    created = []

    def factory(cls, env: dict[str, str], **kwargs):
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        clear_settings_cache()
        if cls is not BasicLogger:
            kwargs["directory"] = str(tmp_path)
        logger = cls(name=f"boolean_{cls.__name__}", **kwargs)
        created.append(logger)
        return logger

    yield factory
    for logger in created:
        logger.__exit__(None, None, None)
    monkeypatch.undo()
    clear_settings_cache()


class TestBooleanArguments:
    """Test boolean arguments override the settings, including False."""

    @pytest.mark.parametrize("cls", [SizeLogger, TimedLogger])
    @pytest.mark.parametrize(("argument", "setting", "expected"), CASES)
    def test_streamhandler(self, make_logger, cls, argument, setting, expected):
        logger = make_logger(cls, {"LOG_STREAM_HANDLER": setting}, streamhandler=argument)
        assert any(type(handler) is logging.StreamHandler for handler in logger.handlers) is expected

    @pytest.mark.parametrize("cls", [BasicLogger, SizeLogger, TimedLogger])
    @pytest.mark.parametrize(("argument", "setting", "expected"), CASES)
    def test_showlocation(self, make_logger, cls, argument, setting, expected):
        logger = make_logger(cls, {"LOG_SHOW_LOCATION": setting}, showlocation=argument)
        record = logging.makeLogRecord({"msg": "hello", "levelname": "INFO", "filename": "where.py"})
        assert ("where.py" in logger.handlers[0].format(record)) is expected
