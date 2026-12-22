import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))

from ivass_reg.config import load_config  # noqa: E402

NOW = "2026-12-22T08:00:00+00:00"


@pytest.fixture(scope="session")
def cfg():
    return load_config(REPO / "config")


@pytest.fixture
def temp_repo(tmp_path):
    """A copy of the configuration in a temporary folder, for end-to-end runs."""
    shutil.copytree(REPO / "config", tmp_path / "config")
    (tmp_path / "data" / "overrides").mkdir(parents=True)
    return tmp_path


def quiet(*args, **kwargs):
    pass
