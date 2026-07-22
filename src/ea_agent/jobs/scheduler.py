"""APScheduler singleton for background job management.

Uses a BackgroundScheduler so it runs in a daemon thread alongside FastAPI
without blocking the event loop.  Jobs are stored in SQLite so they survive
server restarts.
"""

import logging
from functools import lru_cache
from pathlib import Path

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler

logger = logging.getLogger(__name__)

_DB_PATH = Path("data/jobs.db")
_DB_URL = f"sqlite:///{_DB_PATH}"


@lru_cache(maxsize=1)
def get_scheduler() -> BackgroundScheduler:
    """Return the application-wide APScheduler instance (singleton)."""
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    scheduler = BackgroundScheduler(
        jobstores={"default": SQLAlchemyJobStore(url=_DB_URL)},
        executors={"default": ThreadPoolExecutor(max_workers=4)},
        job_defaults={
            "coalesce": True,       # merge missed runs into one
            "max_instances": 1,     # never run the same job twice in parallel
            "misfire_grace_time": 60 * 5,  # allow up to 5 min late start
        },
    )
    return scheduler


def start_scheduler() -> None:
    """Start the scheduler (called once on app startup)."""
    scheduler = get_scheduler()
    if not scheduler.running:
        scheduler.start()
        logger.info("APScheduler started — job store: %s", _DB_URL)


def stop_scheduler() -> None:
    """Gracefully stop the scheduler (called on app shutdown)."""
    scheduler = get_scheduler()
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("APScheduler stopped")
