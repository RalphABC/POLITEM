from fastapi.testclient import TestClient

from politem.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["estado"] == "ok"


def test_inicio_en_espanol():
    r = client.get("/")
    assert r.status_code == 200 and "Sistema POLITEM" in r.text
