"""Pydantic request/response models for the agent API."""

from pydantic import BaseModel, Field


class AgentRequest(BaseModel):
    """A user message sent to the supervisor agent."""

    message: str = Field(
        ..., min_length=1, description="The user's request, e.g. 'Prepare my morning briefing'"
    )
    thread_id: str | None = Field(
        default=None,
        description="Conversation/session id for memory (Module 8); new thread if omitted.",
    )


class AgentResponse(BaseModel):
    """The supervisor agent's final answer, or a pending-approval notification."""

    reply: str = Field(..., description="The agent's response or approval prompt")
    thread_id: str = Field(..., description="The thread/session id this response belongs to")
    pending_approval: bool = Field(default=False, description="True when a write action is paused waiting for user approval")
    approval_id: str | None = Field(default=None, description="ID to pass to POST /approvals/{id}/approve or /reject")


class ErrorResponse(BaseModel):
    """Shape of an error response returned by the API."""

    error: str
    detail: str | None = None
