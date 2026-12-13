"""API integration tests for ChatCapitalHumain FastAPI routes."""

from fastapi.testclient import TestClient

from backend.main import app


def test_health_and_catalog():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/_stcore/health").text == "ok"

    resp = client.get("/api/catalog")
    assert resp.status_code == 200
    data = resp.json()
    assert data["questions_count"] == 52
    assert data["schools_count"] == 7
    assert len(data["topics"]) == 5
    assert len(data["db_questions"]) == 99
    assert len(data["starters"]) == 3

    resp_en = client.get("/api/catalog", params={"lang": "en"})
    assert resp_en.status_code == 200
    data_en = resp_en.json()
    assert len(data_en["starters"]) == 3
    assert data_en["starters"][0]["label"] != data["starters"][0]["label"]
    assert data_en["topics"][0]["label"] != data["topics"][0]["label"]
    assert (
        data_en["topics"][0]["questions"][0]["question"]
        != data["topics"][0]["questions"][0]["question"]
    )


def test_chat_mock_streaming(monkeypatch):
    monkeypatch.setenv("CHAT_MOCK_AGENT", "1")
    client = TestClient(app)

    with client.stream(
        "POST",
        "/api/chat",
        json={"turn_id": "cap-mock-1", "message": "Études collégiales", "mode": "direct"},
    ) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())

    assert "event: message.start" in body
    assert "event: chart" in body
    assert "event: text.delta" in body
    assert "event: message.end" in body


def test_serves_built_index_html():
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
