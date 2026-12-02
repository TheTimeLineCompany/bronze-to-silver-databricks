import sys
from pathlib import Path

import pytest

ADDON = Path(__file__).resolve().parent.parent
REPO = ADDON.parent.parent
for p in (ADDON, REPO, REPO / "tests"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
sys.dont_write_bytecode = True


@pytest.fixture(autouse=True)
def _test_root(tmp_path, monkeypatch):
    """Same write guard as the framework tests: everything under tmp_path."""
    monkeypatch.setenv("B2S_TEST", "1")
    monkeypatch.setenv("B2S_TEST_ROOT", str(tmp_path))
    monkeypatch.setenv("B2S_USER", "worker@example.com")
    yield
