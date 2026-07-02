"""Tests for the FastAPI app (Module 3: routes, schemas, and the app factory).

These tests use FastAPI's TestClient, which calls the app in-process (no real
network or running server). They check the HTTP-level contract: status codes
and JSON response shapes for /health and /agent/run, including request
validation handled automatically by Pydantic via the schemas in
src/ea_agent/app/schemas.py.
"""

from fastapi.testclient import TestClient

from ea_agent.app.main import app

client = TestClient(app)


def test_health() -> None:
    """GET /health should report liveness with a 200 and {"status": "ok"}.

    This is the contract Docker/load balancers/CI will rely on (Module 12)
    to decide whether the service is up.
    """
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_agent_run_returns_reply() -> None:
    """POST /agent/run with a valid message returns 200 with a non-empty reply and thread_id.

    Module 4 wired get_llm() into this route so Claude now responds with a
    real answer. This test locks in the response shape (AgentResponse:
    reply + thread_id) so Module 7 can swap in the full LangGraph supervisor
    without breaking the API contract.
    """
    response = client.post("/agent/run", json={"message": "Prepare my morning briefing"})
    assert response.status_code == 200

    body = response.json()
    assert isinstance(body["reply"], str)
    assert len(body["reply"]) > 0
    assert "thread_id" in body


def test_agent_run_preserves_thread_id() -> None:
    """If a thread_id is supplied, the same thread_id is returned unchanged.

    This is the session-id contract that Module 8 (memory/state) will rely
    on to keep a conversation tied to one thread across requests.
    """
    response = client.post(
        "/agent/run",
        json={"message": "hello", "thread_id": "abc-123"},
    )
    assert response.status_code == 200
    assert response.json()["thread_id"] == "abc-123"


def test_agent_run_requires_message() -> None:
    """POST /agent/run with no body fields is rejected with 422.

    Confirms that Pydantic validation (the `message` field is required in
    AgentRequest) is actually enforced, not just declared.
    """
    response = client.post("/agent/run", json={})
    assert response.status_code == 422
