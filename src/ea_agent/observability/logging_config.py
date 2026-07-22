"""Structured JSON logging configuration.

In production, plain-text logs are hard to filter and search.  JSON logs can
be ingested by any log aggregation system (Loki, Datadog, CloudWatch, etc.)
and queried by field.  Each log line looks like:

  {"ts": "2026-07-22T07:00:01Z", "level": "INFO", "name": "ea_agent.agents.supervisor",
   "message": "Agent run complete", "thread_id": "abc-123", "duration_ms": 4210}

If python-json-logger is not installed the function falls back to a standard
formatted handler so the app always starts.
"""

import logging


def setup_logging(level: str = "INFO") -> None:
    """Replace the root logger's handlers with a structured JSON handler."""
    try:
        # python-json-logger >=3 moved to pythonjsonlogger.json
        try:
            from pythonjsonlogger.json import JsonFormatter
        except ImportError:
            from pythonjsonlogger.jsonlogger import JsonFormatter  # type: ignore[no-redef]

        handler = logging.StreamHandler()
        handler.setFormatter(
            JsonFormatter(
                fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
                rename_fields={"levelname": "level", "asctime": "ts"},
                datefmt="%Y-%m-%dT%H:%M:%SZ",
            )
        )
    except ImportError:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )

    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.handlers = [handler]

    # Quiet noisy third-party libraries
    for noisy in ("httpcore", "httpx", "urllib3", "openai", "langchain"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
