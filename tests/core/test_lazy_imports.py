import pytest
import subprocess
import sys


def _run(code: str) -> str:
    """Run code in a fresh interpreter and return its output."""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, timeout=60)
    return result.stdout.strip()


class TestLazyImports:
    """Test package import behaviour in a fresh interpreter."""

    @pytest.mark.skipif(sys.version_info < (3, 15), reason="requires lazy imports")
    def test_import_does_not_load_dotenv(self):
        assert _run("import sys, pythonlogs; print('dotenv' in sys.modules)") == "False"

    def test_public_names_resolve(self):
        code = "import pythonlogs; print(all(getattr(pythonlogs, n) is not None for n in pythonlogs.__all__))"
        assert _run(code) == "True"

    def test_star_import_exposes_public_names(self):
        assert _run("from pythonlogs import *; print(LogLevel.INFO, BasicLogger.__name__)") == "INFO BasicLogger"

    def test_core_subpackage_is_reachable(self):
        assert _run("import pythonlogs; print(pythonlogs.core.constants.LogLevel.INFO)") == "INFO"

    def test_creating_a_logger_does_not_load_pydantic(self):
        code = "import sys, pythonlogs; pythonlogs.BasicLogger(name='x'); print('pydantic' in sys.modules)"
        assert _run(code) == "False"
