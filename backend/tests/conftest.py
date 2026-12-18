import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture
def client(tmp_path, monkeypatch):
    import repositories
    from main import app

    monkeypatch.setattr(repositories, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(repositories, "TEMPLATE_PATH", tmp_path / "missing-template.xlsx")
    with TestClient(app) as test_client:
        yield test_client
