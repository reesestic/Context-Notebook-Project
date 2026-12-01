import pytest

from notebook.store import Notebook


@pytest.fixture
def nb(tmp_path):
    return Notebook(tmp_path / "data")


@pytest.fixture
def project(nb):
    nb.create_project("Demo Project", "A small project used in tests.")
    return "demo-project"
