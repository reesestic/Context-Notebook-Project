import os

import pytest

from notebook.store import Notebook


@pytest.fixture
def nb(tmp_path):
    return Notebook(tmp_path / "data")


@pytest.fixture
def project(nb):
    nb.create_project("Demo Project", "A small project used in tests.")
    return "demo-project"


@pytest.fixture
def make_symlink():
    """Create a link, skipping only when Windows symlink privilege is unavailable."""
    def create(link_path, target):
        try:
            link_path.symlink_to(target)
        except OSError as exc:
            if os.name == "nt" and getattr(exc, "winerror", None) == 1314:
                pytest.skip("Windows symlink privilege is unavailable for this account")
            raise

    return create
