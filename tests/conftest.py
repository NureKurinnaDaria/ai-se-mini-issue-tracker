import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test.db"


@pytest.fixture
def client(db_path):
    with TestClient(create_app(db_path)) as c:
        yield c

@pytest.fixture(autouse=True)
def _clean_triage_env(monkeypatch):
    for name in ("TRIAGE_PROVIDER", "TRIAGE_MOCK_REPLY", "TRIAGE_AGENT"):
        monkeypatch.delenv(name, raising=False)
