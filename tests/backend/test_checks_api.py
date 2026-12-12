from datetime import datetime
from decimal import Decimal

from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.routers.checks import get_db

class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self

    def all(self):
        return self.rows

    def first(self):
        return self.rows[0] if self.rows else None

    def one(self):
        return self.rows[0]

class FakeDB:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.committed = False
        self.closed = False

    def execute(self, query, params=None):
        return FakeResult(self.rows)

    def commit(self):
        self.committed = True

    def rollback(self):
        pass

    def close(self):
        self.closed = True

def make_client(fake_db):
    def override_get_db():
        try:
            yield fake_db
        finally:
            fake_db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)

def test_get_checks_returns_list():
    fake_db = FakeDB([
        {
            "check_id": 101,
            "created_at": datetime(2026, 12, 1, 12, 0),
            "check_sum": Decimal("150.00"),
            "user_id": 1,
            "org_id": 1,
            "invoice_id": 1,
            "payment_type": "CARD",
        }
    ])
    client = make_client(fake_db)

    try:
        response = client.get("/api/checks/")

        assert response.status_code == 200
        data = response.json()
        assert data["total_on_page"] == 1
        assert data["data"][0]["check_id"] == 101
        assert data["data"][0]["payment_type"] == "CARD"
    finally:
        app.dependency_overrides.clear()

def test_get_check_returns_404_when_missing():
    fake_db = FakeDB([])
    client = make_client(fake_db)

    try:
        response = client.get("/api/checks/999999")

        assert response.status_code == 404
        assert response.json()["error"] == "HTTP Error"
    finally:
        app.dependency_overrides.clear()

def test_get_checks_rejects_invalid_limit():
    fake_db = FakeDB([])
    client = make_client(fake_db)

    try:
        response = client.get("/api/checks/?limit=0")

        assert response.status_code == 422
        assert response.json()["error"] == "Validation Error"
    finally:
        app.dependency_overrides.clear()