"""Smoke test to verify the built package works correctly."""

from pythonlogs import BasicLogger, SizeLogger, TimedLogger, __version__

assert __version__, "Version should not be empty"
assert BasicLogger, "BasicLogger should be importable"
assert TimedLogger, "TimedLogger should be importable"
assert SizeLogger, "SizeLogger should be importable"

print(f"pythonlogs {__version__} OK")
