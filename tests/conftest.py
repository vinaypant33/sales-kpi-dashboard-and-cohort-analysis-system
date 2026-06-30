import pytest

from kpiboard.generate import generate, write_landing
from kpiboard.load import connect
from kpiboard.refresh import refresh


@pytest.fixture(scope="session")
def data():
    return generate(months=15, seed=3)


@pytest.fixture()
def landing(tmp_path, data):
    write_landing(data, tmp_path / "landing")
    return tmp_path / "landing"


@pytest.fixture()
def db(tmp_path, landing):
    path = tmp_path / "kpi.db"
    conn = connect(path)
    refresh(conn, landing)
    yield conn, path
    conn.close()
