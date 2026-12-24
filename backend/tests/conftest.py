import os
import tempfile
from pathlib import Path

import pytest


_test_db = Path(tempfile.gettempdir()) / "ozon_wb_analytics_test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_test_db.as_posix()}"

from fastapi.testclient import TestClient

from app.bootstrap import init_db
from app.db import Base, engine
from app.main import app
from app.seed import seed


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=engine)
    init_db()
    seed()
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, username: str, password: str) -> dict:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture
def viewer_headers(client):
    return login(client, "viewer", "viewer123")


@pytest.fixture
def operator_headers(client):
    return login(client, "operator", "operator123")


@pytest.fixture
def admin_headers(client):
    return login(client, "admin", "admin123")
