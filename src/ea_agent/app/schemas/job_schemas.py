"""Pydantic schemas for the /jobs endpoints (Module 10)."""

from typing import Literal

from pydantic import BaseModel, Field


class CreateJobRequest(BaseModel):
    """Request body for POST /jobs — schedule a new recurring job."""

    name: str = Field(..., description="Human-readable label, e.g. 'Daily Morning Briefing'")
    job_type: Literal["morning_briefing"] = Field(
        ..., description="Which built-in job to schedule"
    )
    hour: int = Field(7, ge=0, le=23, description="Hour of day to run (24-hour clock, UTC)")
    minute: int = Field(0, ge=0, le=59, description="Minute of hour to run")
    timezone: str = Field("UTC", description="IANA timezone, e.g. 'Africa/Lagos'")
    thread_id: str | None = Field(
        default=None,
        description="Conversation thread id; defaults to 'scheduled-{job_type}'",
    )


class JobInfo(BaseModel):
    """Metadata about a scheduled job returned by GET /jobs."""

    id: str = Field(..., description="Unique job id")
    name: str = Field(..., description="Human-readable label")
    job_type: str = Field(..., description="Built-in job type")
    trigger: str = Field(..., description="Cron expression summary, e.g. 'cron[hour=7, minute=0]'")
    next_run: str | None = Field(None, description="ISO-8601 datetime of the next scheduled run")
    status: str = Field(..., description="'scheduled' | 'paused'")


class TriggerJobResponse(BaseModel):
    """Returned by POST /jobs/{id}/run."""

    id: str
    message: str = Field(..., description="Confirmation that the job was queued for immediate run")
