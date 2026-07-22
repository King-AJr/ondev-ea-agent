"""Prometheus metrics — HTTP auto-instrumentation + custom business counters.

HTTP metrics are added automatically by prometheus-fastapi-instrumentator.
Custom metrics (agent runs, tool calls, approvals) are defined here and
imported by the components that record them.
"""

from prometheus_client import Counter, Histogram
from prometheus_fastapi_instrumentator import Instrumentator

# ---------------------------------------------------------------------------
# Custom business metrics
# ---------------------------------------------------------------------------

agent_runs_total = Counter(
    "ea_agent_runs_total",
    "Total supervisor agent invocations, classified by outcome",
    ["status"],  # "success" | "interrupt" | "error"
)

agent_run_duration_seconds = Histogram(
    "ea_agent_run_duration_seconds",
    "End-to-end wall-clock time for one supervisor agent run",
    buckets=[0.5, 1, 2, 5, 10, 20, 30, 60, 120],
)

tool_calls_total = Counter(
    "ea_tool_calls_total",
    "Total specialist-tool invocations by the supervisor",
    ["tool_name"],
)

approval_requests_total = Counter(
    "ea_approval_requests_total",
    "Total guardrail interrupts that created a pending approval",
)


# ---------------------------------------------------------------------------
# Instrumentator setup
# ---------------------------------------------------------------------------

def setup_prometheus(app) -> None:
    """Add Prometheus HTTP middleware and expose the /metrics endpoint."""
    Instrumentator(
        excluded_handlers=["/metrics", "/health"],
    ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=True)
