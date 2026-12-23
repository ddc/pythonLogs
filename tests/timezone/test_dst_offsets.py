import logging
import pytest
import sys
import time
from pythonlogs.basic import BasicLogger
from pythonlogs.size import SizeLogger
from pythonlogs.timed import TimedLogger

WINTER = 1705320000.0
SUMMER = 1721044800.0
SPRING_FORWARD = 1710054000.0
FALL_BACK = 1730613600.0
GOOSE_BAY_SPRING_FORWARD = 954648060.0


def _format_at(logger: logging.Logger, seconds: float) -> str:
    """Format a record created at the given time with the first handler."""
    record = logging.makeLogRecord({"created": seconds, "msecs": 0.0, "levelname": "INFO", "msg": "hello"})
    return logger.handlers[0].format(record)


@pytest.fixture(params=["basic", "size", "timed"])
def make_logger(request, tmp_path):
    """Return a factory that builds each logger type and closes its handlers."""
    created = []

    def factory(timezone: str) -> logging.Logger:
        name = f"dst_{request.param}"
        if request.param == "basic":
            logger = BasicLogger(name=name, timezone=timezone).init()
        else:
            cls = SizeLogger if request.param == "size" else TimedLogger
            logger = cls(name=name, timezone=timezone, directory=str(tmp_path), filenames=["dst.log"]).init()
        created.append(logger)
        return logger

    yield factory
    for logger in created:
        BasicLogger.cleanup_logger(logger)


class TestDaylightSavingOffsets:
    """Test the printed UTC offset follows each record's own time."""

    def test_same_logger_prints_winter_and_summer_offsets(self, make_logger):
        logger = make_logger("America/New_York")
        assert _format_at(logger, WINTER).startswith("[2024-01-15T07:00:00.000-0500]:[INFO]:")
        assert _format_at(logger, SUMMER).startswith("[2024-07-15T08:00:00.000-0400]:[INFO]:")

    @pytest.mark.parametrize(
        ("transition", "before", "after"),
        [
            (SPRING_FORWARD, "2024-03-10T01:59:59.000-0500", "2024-03-10T03:00:00.000-0400"),
            (FALL_BACK, "2024-11-03T01:59:59.000-0400", "2024-11-03T01:00:00.000-0500"),
        ],
    )
    def test_offset_changes_exactly_at_the_transition(self, make_logger, transition, before, after):
        logger = make_logger("America/New_York")
        assert _format_at(logger, transition - 1).startswith(f"[{before}]")
        assert _format_at(logger, transition).startswith(f"[{after}]")

    def test_transition_one_minute_past_midnight(self, make_logger):
        logger = make_logger("America/Goose_Bay")
        assert _format_at(logger, GOOSE_BAY_SPRING_FORWARD - 1).startswith("[2000-04-02T00:00:59.000-0400]")
        assert _format_at(logger, GOOSE_BAY_SPRING_FORWARD).startswith("[2000-04-02T01:01:00.000-0300]")

    @pytest.mark.skipif(sys.platform == "win32", reason="requires time.tzset")
    def test_localtime_offset_follows_dst(self, make_logger, monkeypatch):
        with monkeypatch.context() as patch:
            patch.setenv("TZ", "EST5EDT,M3.2.0,M11.1.0")
            time.tzset()
            logger = make_logger("localtime")
            winter, summer = _format_at(logger, WINTER), _format_at(logger, SUMMER)
        time.tzset()
        assert winter.startswith("[2024-01-15T07:00:00.000-0500]")
        assert summer.startswith("[2024-07-15T08:00:00.000-0400]")

    def test_lowercase_utc_prints_utc_offset(self, make_logger):
        assert _format_at(make_logger("utc"), SUMMER).startswith("[2024-07-15T12:00:00.000+0000]")

    def test_record_is_not_given_extra_attributes(self, make_logger):
        record = logging.makeLogRecord({"msg": "hello"})
        before = set(vars(record))
        make_logger("America/New_York").handlers[0].format(record)
        assert set(vars(record)) - before <= {"message", "asctime"}
