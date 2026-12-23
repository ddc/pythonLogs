import logging
import os
import pytest
import time
from pythonlogs import BasicLogger, SizeLogger, TimedLogger, clear_settings_cache
from pythonlogs.core.log_utils import clear_directory_cache

DAY = 24 * 60 * 60


@pytest.fixture
def make_logger(monkeypatch, tmp_path):
    """Return a factory that builds a file logger under default settings and closes it."""
    for key in [k for k in os.environ if k.upper().startswith("LOG_")]:
        monkeypatch.delenv(key)
    monkeypatch.chdir(tmp_path)
    clear_settings_cache()
    clear_directory_cache()
    created = []

    def factory(cls, **kwargs):
        options = {"name": "zero_empty", **kwargs}
        if cls is not BasicLogger:
            options = {"directory": str(tmp_path), "filenames": ["a.log"], "streamhandler": False, **options}
        logger = cls(**options)
        created.append(logger)
        return logger

    yield factory
    for logger in created:
        logger.__exit__(None, None, None)
    monkeypatch.undo()
    clear_settings_cache()
    clear_directory_cache()


def _add_old_archive(directory):
    """Create an archive last modified a year ago."""
    path = directory / "old_1.log.gz"
    path.write_bytes(b"")
    os.utime(path, (time.time() - 365 * DAY,) * 2)
    return path


class TestZeroArguments:
    """Test zero is respected instead of falling back to the settings."""

    @pytest.mark.parametrize(("daystokeep", "kept"), [(0, True), (7, False)])
    def test_size_logger_rotates_and_keeps_old_logs(self, make_logger, tmp_path, daystokeep, kept):
        old = _add_old_archive(tmp_path)
        logger = make_logger(SizeLogger, daystokeep=daystokeep)
        logger.handlers[0].maxBytes = 200
        for _ in range(5):
            logger.info("x" * 100)
        assert (tmp_path / "a_1.log.gz").exists()
        assert old.exists() is kept

    @pytest.mark.parametrize(("daystokeep", "kept"), [(0, True), (7, False)])
    def test_timed_logger_rotates_and_keeps_old_logs(self, make_logger, tmp_path, daystokeep, kept):
        old = _add_old_archive(tmp_path)
        logger = make_logger(TimedLogger, daystokeep=daystokeep)
        logger.info("hello")
        logger.handlers[0].doRollover()
        assert len(list(tmp_path.glob("a_*.log.gz"))) == 1
        assert old.exists() is kept

    def test_zero_days_from_environment_still_rotates(self, make_logger, monkeypatch, tmp_path):
        monkeypatch.setenv("LOG_DAYS_TO_KEEP", "0")
        clear_settings_cache()
        logger = make_logger(SizeLogger)
        logger.handlers[0].maxBytes = 200
        for _ in range(5):
            logger.info("x" * 100)
        assert (tmp_path / "a_1.log.gz").exists()

    def test_zero_size_never_rotates(self, make_logger):
        assert make_logger(SizeLogger, maxmbytes=0).handlers[0].maxBytes == 0


class TestEmptyArguments:
    """Test empty text and lists fall back to the settings."""

    @pytest.mark.parametrize("cls", [BasicLogger, SizeLogger, TimedLogger])
    def test_empty_name_does_not_use_the_root_logger(self, make_logger, cls):
        assert make_logger(cls, name="").name == "app"

    @pytest.mark.parametrize("cls", [SizeLogger, TimedLogger])
    @pytest.mark.parametrize("filenames", [[], ()])
    def test_empty_filenames_use_the_default_file(self, make_logger, cls, filenames):
        handler = make_logger(cls, filenames=filenames).handlers[0]
        assert os.path.basename(handler.baseFilename) == "app.log"

    @pytest.mark.parametrize("cls", [SizeLogger, TimedLogger])
    def test_empty_text_uses_the_defaults(self, make_logger, tmp_path, cls):
        empty = dict.fromkeys(("level", "directory", "encoding", "datefmt", "timezone"), "")
        logger = make_logger(cls, **empty)
        handler = logger.handlers[0]
        assert logger.level == logging.INFO
        assert os.path.dirname(handler.baseFilename) == str((tmp_path / "logs").resolve())
        assert handler.encoding == "UTF-8"
        assert "+0000]" in handler.format(logging.makeLogRecord({"msg": "hello"}))
