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
    """The supervisor agent's final answer."""

    reply: str = Field(..., description="The agent's final natural-language response")
    thread_id: str = Field(..., description="The thread/session id this response belongs to")


class ErrorResponse(BaseModel):
    """Shape of an error response returned by the API."""

    error: str
    detail: str | None = None
