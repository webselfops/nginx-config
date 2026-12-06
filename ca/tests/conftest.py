from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _isolated_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run every test in a temp directory.

    The CLI defaults to the current directory, so this guarantees tests can never
    read or overwrite the real CA key in ca/private (which CI cannot decrypt).
    """
    monkeypatch.chdir(tmp_path)
    return tmp_path
