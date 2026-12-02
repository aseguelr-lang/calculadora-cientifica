from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_calculate_ok():
    res = client.post("/api/calculate", json={"expression": "2sin(30) + √16", "angle_mode": "deg"})
    assert res.status_code == 200
    body = res.json()
    assert body["result"] == 5
    assert body["formatted"] == "5"


def test_calculate_error_returns_400():
    res = client.post("/api/calculate", json={"expression": "1/0"})
    assert res.status_code == 400
    assert "cero" in res.json()["detail"]


def test_calculate_validation_error():
    res = client.post("/api/calculate", json={"expression": "1", "angle_mode": "grad"})
    assert res.status_code == 422


def test_history_flow():
    client.delete("/api/history")
    client.post("/api/calculate", json={"expression": "1+1"})
    client.post("/api/calculate", json={"expression": "2+2", "save": False})
    items = client.get("/api/history").json()
    assert [i["expression"] for i in items] == ["1+1"]
    assert client.delete("/api/history").status_code == 204
    assert client.get("/api/history").json() == []


def test_functions_catalog():
    res = client.get("/api/functions")
    assert res.status_code == 200
    assert any(f["name"].startswith("sin") for f in res.json())


def test_index_served():
    res = client.get("/")
    assert res.status_code == 200
    assert "Calculadora" in res.text
