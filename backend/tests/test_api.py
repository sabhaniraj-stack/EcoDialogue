import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import app  # noqa: E402

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_confirm_rejects_incomplete_profile():
    r = client.post("/confirm", json={"session_id": "s", "profile": {"diet": "vegan"}})
    assert r.status_code == 422
    assert "home_type" in r.json()["detail"]["missing"]


def test_unimplemented_routes_say_so():
    assert client.post("/chat", json={"message": "hi"}).status_code == 501
    assert client.post("/scenario", json={"session_id": "s", "changes": {}}).status_code == 501
