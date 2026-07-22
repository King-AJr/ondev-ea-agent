"""Tests for Module 11 — Observability.

Group 1 — Unit tests (no external calls):
  Verify Prometheus metrics are defined, structured logging works, and
  the /metrics endpoint is reachable.

Group 2 — Integration tests (real Langfuse):
  Skipped unless LANGFUSE_PUBLIC_KEY is set in .env.
"""

import logging

import pytest
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from ea_agent.app.main import app
from ea_agent.core.config import get_settings
from ea_agent.observability.metrics import (
    agent_run_duration_seconds,
    agent_runs_total,
    approval_requests_total,
    tool_calls_total,
)

# ---------------------------------------------------------------------------
# Unit tests — metric objects
# ---------------------------------------------------------------------------


def test_custom_metrics_are_registered() -> None:
    """All four custom business metrics are registered in the Prometheus registry.

    prometheus_client stores counter base names without the '_total' suffix.
    """
    names = {m.name for m in REGISTRY.collect()}
    assert "ea_agent_runs" in names               # Counter — exported as ea_agent_runs_total
    assert "ea_agent_run_duration_seconds" in names  # Histogram
    assert "ea_tool_calls" in names               # Counter — exported as ea_tool_calls_total
    assert "ea_approval_requests" in names        # Counter — exported as ea_approval_requests_total


def test_agent_runs_counter_has_status_label() -> None:
    """ea_agent_runs_total accepts a 'status' label."""
    before = _get_counter_value(agent_runs_total, {"status": "success"})
    agent_runs_total.labels(status="success").inc()
    after = _get_counter_value(agent_runs_total, {"status": "success"})
    assert after == before + 1


def test_tool_calls_counter_has_tool_name_label() -> None:
    """ea_tool_calls_total accepts a 'tool_name' label."""
    before = _get_counter_value(tool_calls_total, {"tool_name": "test_tool"})
    tool_calls_total.labels(tool_name="test_tool").inc()
    after = _get_counter_value(tool_calls_total, {"tool_name": "test_tool"})
    assert after == before + 1


def test_approval_requests_counter_increments() -> None:
    """ea_approval_requests_total increments without labels."""
    before = _get_counter_value(approval_requests_total, {})
    approval_requests_total.inc()
    after = _get_counter_value(approval_requests_total, {})
    assert after == before + 1


def test_agent_run_duration_histogram_exists() -> None:
    """ea_agent_run_duration_seconds histogram is created with custom buckets."""
    agent_run_duration_seconds.observe(2.5)
    names = [m.name for m in REGISTRY.collect()]
    assert "ea_agent_run_duration_seconds" in names


# ---------------------------------------------------------------------------
# Unit tests — /metrics endpoint
# ---------------------------------------------------------------------------


def test_metrics_endpoint_returns_200() -> None:
    """GET /metrics responds with HTTP 200 (Prometheus text format)."""
    client = TestClient(app)
    resp = client.get("/metrics")
    assert resp.status_code == 200


def test_metrics_endpoint_content_type_is_prometheus() -> None:
    """GET /metrics uses the Prometheus text exposition MIME type."""
    client = TestClient(app)
    resp = client.get("/metrics")
    ct = resp.headers.get("content-type", "")
    assert "text/plain" in ct or "openmetrics" in ct


def test_metrics_endpoint_contains_custom_metric_names() -> None:
    """GET /metrics body includes our custom ea_agent_* metric names."""
    client = TestClient(app)
    body = client.get("/metrics").text
    assert "ea_agent_runs_total" in body
    assert "ea_agent_run_duration_seconds" in body


def test_metrics_endpoint_excluded_from_http_instrumentation() -> None:
    """/metrics itself must NOT appear as a tracked handler in the HTTP metrics.
    If it did, every Prometheus scrape would bloat the cardinality.
    """
    client = TestClient(app)
    # Hit /metrics several times
    for _ in range(3):
        client.get("/metrics")
    body = client.get("/metrics").text
    # The instrumentator should exclude /metrics from its own handler label
    assert 'handler="/metrics"' not in body


# ---------------------------------------------------------------------------
# Unit tests — structured logging
# ---------------------------------------------------------------------------


def test_setup_logging_sets_log_level() -> None:
    """setup_logging('WARNING') raises the root logger level to WARNING."""
    from ea_agent.observability.logging_config import setup_logging

    setup_logging("WARNING")
    assert logging.getLogger().level == logging.WARNING
    setup_logging("INFO")  # reset for other tests


def test_setup_logging_installs_a_handler() -> None:
    """setup_logging adds at least one handler to the root logger."""
    from ea_agent.observability.logging_config import setup_logging

    logging.getLogger().handlers.clear()
    setup_logging("INFO")
    assert len(logging.getLogger().handlers) >= 1


# ---------------------------------------------------------------------------
# Unit tests — tracing (no real Langfuse keys needed)
# ---------------------------------------------------------------------------


def test_get_langfuse_handler_returns_none_when_unconfigured() -> None:
    """When Langfuse keys are absent the handler returns None gracefully."""
    from ea_agent.observability.tracing import get_langfuse_handler

    # The default .env.example has empty keys, so handler should be None
    settings = get_settings()
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        assert get_langfuse_handler() is None


def test_supervisor_result_has_no_tracing_dependency() -> None:
    """SupervisorResult can be constructed without Langfuse being configured."""
    from ea_agent.agents.supervisor import SupervisorResult

    r = SupervisorResult(reply="hello", pending_approval=False)
    assert r.reply == "hello"


# ---------------------------------------------------------------------------
# Integration test — real Langfuse (skipped unless keys present)
# ---------------------------------------------------------------------------

_settings = get_settings()
skip_langfuse = pytest.mark.skipif(
    not (_settings.langfuse_public_key and _settings.langfuse_secret_key),
    reason="requires LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY in .env",
)


@skip_langfuse
def test_langfuse_handler_is_returned_when_keys_present() -> None:
    """When Langfuse keys are set, get_langfuse_handler() returns a CallbackHandler."""
    from langfuse.langchain import CallbackHandler

    from ea_agent.observability.tracing import get_langfuse_handler

    handler = get_langfuse_handler()
    assert handler is not None
    assert isinstance(handler, CallbackHandler)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_counter_value(counter, labels: dict) -> float:
    """Read the current value of a prometheus_client Counter."""
    for metric in REGISTRY.collect():
        if metric.name == counter._name:
            for sample in metric.samples:
                if sample.labels == labels and sample.name.endswith("_total"):
                    return sample.value
    return 0.0
