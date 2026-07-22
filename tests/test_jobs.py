"""Tests for Module 10 — Background Jobs.

Group 1 — Unit tests (no external API calls):
  Verify scheduler wiring, job registration, schema validation, and route shapes.

Group 2 — Integration tests (real scheduler, real job logic):
  Actually trigger jobs end-to-end. Skipped unless OPENAI_API_KEY is present.
"""

import time

import pytest
from apscheduler.schedulers.background import BackgroundScheduler

from ea_agent.jobs.scheduler import get_scheduler, start_scheduler, stop_scheduler


# ---------------------------------------------------------------------------
# Unit tests — scheduler structure
# ---------------------------------------------------------------------------


def test_get_scheduler_returns_background_scheduler() -> None:
    """get_scheduler() returns an APScheduler BackgroundScheduler."""
    scheduler = get_scheduler()
    assert isinstance(scheduler, BackgroundScheduler)


def test_get_scheduler_is_singleton() -> None:
    """Calling get_scheduler() twice returns the exact same instance."""
    assert get_scheduler() is get_scheduler()


def test_start_and_stop_scheduler() -> None:
    """Scheduler can be started and stopped without raising."""
    scheduler = get_scheduler()
    start_scheduler()
    assert scheduler.running is True
    stop_scheduler()
    assert scheduler.running is False
    # restart so other tests can use it
    start_scheduler()


def test_scheduler_job_store_is_sqlalchemy() -> None:
    """Jobs are stored in the SQLAlchemy (SQLite) job store."""
    scheduler = get_scheduler()
    stores = scheduler._jobstores  # noqa: SLF001  (internal attr, fine for tests)
    assert "default" in stores
    store_class = type(stores["default"]).__name__
    assert "SQLAlchemy" in store_class


# ---------------------------------------------------------------------------
# Unit tests — job registry and route shapes
# ---------------------------------------------------------------------------


def test_job_registry_contains_morning_briefing() -> None:
    """The _JOB_REGISTRY in jobs.py exposes morning_briefing."""
    from ea_agent.app.routes.jobs import _JOB_REGISTRY

    assert "morning_briefing" in _JOB_REGISTRY


def test_morning_briefing_job_is_callable() -> None:
    """morning_briefing_job is callable with a thread_id kwarg."""
    from ea_agent.jobs.briefing import morning_briefing_job
    import inspect

    sig = inspect.signature(morning_briefing_job)
    assert "thread_id" in sig.parameters


def test_create_job_request_schema_validation() -> None:
    """CreateJobRequest validates hour/minute ranges."""
    from ea_agent.app.schemas.job_schemas import CreateJobRequest

    req = CreateJobRequest(name="Briefing", job_type="morning_briefing", hour=7, minute=30)
    assert req.hour == 7
    assert req.minute == 30
    assert req.timezone == "UTC"

    with pytest.raises(Exception):
        CreateJobRequest(name="Bad", job_type="morning_briefing", hour=25, minute=0)


def test_job_routes_are_registered() -> None:
    """The /jobs endpoints appear in the FastAPI OpenAPI schema."""
    from fastapi.testclient import TestClient
    from ea_agent.app.main import app

    client = TestClient(app)
    schema = client.get("/openapi.json").json()
    paths = list(schema["paths"].keys())
    assert "/jobs" in paths
    assert "/jobs/{job_id}" in paths
    assert "/jobs/{job_id}/run" in paths
    assert "/jobs/{job_id}/pause" in paths
    assert "/jobs/{job_id}/resume" in paths


# ---------------------------------------------------------------------------
# Unit tests — schedule / list / delete cycle (no real LLM calls)
# ---------------------------------------------------------------------------


def test_create_and_list_job_via_api() -> None:
    """POST /jobs schedules a job; GET /jobs returns it."""
    from fastapi.testclient import TestClient
    from ea_agent.app.main import app

    client = TestClient(app)

    # schedule a job at an unlikely-to-fire time
    resp = client.post(
        "/jobs",
        json={"name": "Test Briefing", "job_type": "morning_briefing", "hour": 3, "minute": 59},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["id"] == "morning_briefing-0359"
    assert body["status"] == "scheduled"
    assert "next_run" in body

    # list returns the job
    resp = client.get("/jobs")
    assert resp.status_code == 200
    ids = [j["id"] for j in resp.json()]
    assert "morning_briefing-0359" in ids

    # clean up
    client.delete("/jobs/morning_briefing-0359")


def test_get_job_not_found() -> None:
    """GET /jobs/{id} returns 404 for an unknown id."""
    from fastapi.testclient import TestClient
    from ea_agent.app.main import app

    client = TestClient(app)
    resp = client.get("/jobs/does-not-exist")
    assert resp.status_code == 404


def test_pause_and_resume_job_via_api() -> None:
    """Pausing a job sets status to 'paused'; resuming sets it back."""
    from fastapi.testclient import TestClient
    from ea_agent.app.main import app

    client = TestClient(app)

    client.post(
        "/jobs",
        json={"name": "Pause Test", "job_type": "morning_briefing", "hour": 4, "minute": 11},
    )

    pause_resp = client.post("/jobs/morning_briefing-0411/pause")
    assert pause_resp.status_code == 200
    assert pause_resp.json()["status"] == "paused"

    resume_resp = client.post("/jobs/morning_briefing-0411/resume")
    assert resume_resp.status_code == 200
    assert resume_resp.json()["status"] == "scheduled"

    client.delete("/jobs/morning_briefing-0411")


def test_create_job_unknown_type_returns_400() -> None:
    """Posting an unknown job_type is rejected before scheduling."""
    from fastapi.testclient import TestClient
    from ea_agent.app.main import app

    client = TestClient(app)
    resp = client.post(
        "/jobs",
        json={"name": "Bad", "job_type": "unknown_job", "hour": 7, "minute": 0},
    )
    # Pydantic rejects unknown Literal — 422 from schema validation
    assert resp.status_code in (400, 422)


# ---------------------------------------------------------------------------
# Integration tests — real LLM + external services
# ---------------------------------------------------------------------------

from ea_agent.core.config import get_settings

_settings = get_settings()
skip_integration = pytest.mark.skipif(
    not _settings.openai_api_key,
    reason="requires OPENAI_API_KEY — real LLM call",
)


@skip_integration
def test_morning_briefing_job_runs_without_exception() -> None:
    """morning_briefing_job completes without raising when the LLM is available."""
    from ea_agent.jobs.briefing import morning_briefing_job
    import uuid

    # Runs synchronously; should not raise
    morning_briefing_job(thread_id=f"test-briefing-{uuid.uuid4()}")
