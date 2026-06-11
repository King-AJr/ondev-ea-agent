from fastapi.testclient import TestClient

from ea_agent.app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_agent_run_returns_placeholder() -> None:
    response = client.post("/agent/run", json={"message": "Prepare my morning briefing"})
    assert response.status_code == 200

    body = response.json()
    assert "Prepare my morning briefing" in body["reply"]
    assert "thread_id" in body


def test_agent_run_preserves_thread_id() -> None:
    response = client.post(
        "/agent/run",
        json={"message": "hello", "thread_id": "abc-123"},
    )
    assert response.status_code == 200
    assert response.json()["thread_id"] == "abc-123"


def test_agent_run_requires_message() -> None:
    response = client.post("/agent/run", json={})
    assert response.status_code == 422
