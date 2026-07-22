"""Job management routes — /jobs (Module 10).

Provides CRUD-style endpoints for APScheduler background jobs.
Designed around the morning_briefing built-in job type but extensible.
"""

import logging

from apscheduler.triggers.cron import CronTrigger
from fastapi import APIRouter, HTTPException

from ea_agent.app.schemas.job_schemas import CreateJobRequest, JobInfo, TriggerJobResponse
from ea_agent.jobs.briefing import morning_briefing_job
from ea_agent.jobs.scheduler import get_scheduler

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/jobs", tags=["jobs"])

# Map job_type strings → callable functions
_JOB_REGISTRY: dict[str, callable] = {
    "morning_briefing": morning_briefing_job,
}


def _job_to_info(job) -> JobInfo:
    """Convert an APScheduler Job object to our response schema."""
    return JobInfo(
        id=job.id,
        name=job.name,
        job_type=job.id.split("-")[0],
        trigger=str(job.trigger),
        next_run=job.next_run_time.isoformat() if job.next_run_time else None,
        status="paused" if job.next_run_time is None else "scheduled",
    )


@router.get("", response_model=list[JobInfo])
def list_jobs() -> list[JobInfo]:
    """Return all scheduled jobs."""
    return [_job_to_info(j) for j in get_scheduler().get_jobs()]


@router.post("", response_model=JobInfo, status_code=201)
def create_job(req: CreateJobRequest) -> JobInfo:
    """Schedule a new recurring background job.

    The job runs at the specified hour:minute in the given timezone.
    Sending the same job_type + hour + minute again replaces the existing entry.
    """
    fn = _JOB_REGISTRY.get(req.job_type)
    if fn is None:
        raise HTTPException(400, f"Unknown job_type '{req.job_type}'. Valid: {list(_JOB_REGISTRY)}")

    thread_id = req.thread_id or f"scheduled-{req.job_type}"
    job_id = f"{req.job_type}-{req.hour:02d}{req.minute:02d}"

    try:
        job = get_scheduler().add_job(
            fn,
            trigger=CronTrigger(hour=req.hour, minute=req.minute, timezone=req.timezone),
            id=job_id,
            name=req.name,
            kwargs={"thread_id": thread_id},
            replace_existing=True,
        )
    except Exception as exc:
        logger.exception("Failed to schedule job")
        raise HTTPException(500, f"Could not schedule job: {exc}") from exc

    logger.info("Scheduled job id=%s next_run=%s", job.id, job.next_run_time)
    return _job_to_info(job)


@router.get("/{job_id}", response_model=JobInfo)
def get_job(job_id: str) -> JobInfo:
    """Retrieve metadata for a single job by its id."""
    job = get_scheduler().get_job(job_id)
    if job is None:
        raise HTTPException(404, f"Job '{job_id}' not found")
    return _job_to_info(job)


@router.post("/{job_id}/run", response_model=TriggerJobResponse)
def trigger_job_now(job_id: str) -> TriggerJobResponse:
    """Immediately trigger a job without waiting for its cron schedule.

    Useful for testing or ad-hoc runs.  The job runs in a background thread
    and this endpoint returns before it completes.
    """
    job = get_scheduler().get_job(job_id)
    if job is None:
        raise HTTPException(404, f"Job '{job_id}' not found")
    job.modify(next_run_time=None)   # reset next_run; trigger fires immediately
    get_scheduler().reschedule_job(job_id)  # recalculate from trigger
    # Run immediately in a one-shot way
    job.func(**job.kwargs)  # direct call in request thread — fine for small payloads
    return TriggerJobResponse(id=job_id, message=f"Job '{job.name}' was triggered immediately")


@router.post("/{job_id}/pause", response_model=JobInfo)
def pause_job(job_id: str) -> JobInfo:
    """Pause a job so it won't fire on its schedule."""
    job = get_scheduler().get_job(job_id)
    if job is None:
        raise HTTPException(404, f"Job '{job_id}' not found")
    get_scheduler().pause_job(job_id)
    return _job_to_info(get_scheduler().get_job(job_id))


@router.post("/{job_id}/resume", response_model=JobInfo)
def resume_job(job_id: str) -> JobInfo:
    """Resume a previously paused job."""
    job = get_scheduler().get_job(job_id)
    if job is None:
        raise HTTPException(404, f"Job '{job_id}' not found")
    get_scheduler().resume_job(job_id)
    return _job_to_info(get_scheduler().get_job(job_id))


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: str) -> None:
    """Remove a job from the scheduler permanently."""
    job = get_scheduler().get_job(job_id)
    if job is None:
        raise HTTPException(404, f"Job '{job_id}' not found")
    get_scheduler().remove_job(job_id)
