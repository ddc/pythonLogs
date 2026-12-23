import pytest
import shutil
from pythonlogs import SizeLogger, TimedLogger
from pythonlogs.core.log_utils import check_directory_permissions, clear_directory_cache


@pytest.fixture(autouse=True)
def _clean_directory_cache():
    clear_directory_cache()
    yield
    clear_directory_cache()


class TestMissingDirectory:
    """Test a log directory removed after its first check is created again."""

    @pytest.mark.parametrize("cls", [SizeLogger, TimedLogger])
    def test_new_logger_recreates_deleted_directory(self, tmp_path, cls):
        directory = tmp_path / "logs"
        options = {"directory": str(directory), "filenames": ["a.log"], "streamhandler": False}
        with cls(name="missing_first", **options):
            pass
        shutil.rmtree(directory)
        with cls(name="missing_second", **options) as logger:
            logger.info("hello")
        assert "hello" in (directory / "a.log").read_text()

    def test_relative_directory_follows_the_working_directory(self, tmp_path, monkeypatch):
        for name in ("one", "two"):
            (tmp_path / name).mkdir()
            monkeypatch.chdir(tmp_path / name)
            check_directory_permissions("logs")
            assert (tmp_path / name / "logs").is_dir()
