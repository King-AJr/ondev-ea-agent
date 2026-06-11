"""Agent entrypoint route."""

import uuid

from fastapi import APIRouter

from ea_agent.app.schemas.schemas import AgentRequest, AgentResponse

router = APIRouter(tags=["agent"])


@router.post("/agent/run", response_model=AgentResponse)
def run_agent(request: AgentRequest) -> AgentResponse:
    """Entrypoint for the supervisor agent.

    The LangGraph supervisor is wired in during Module 7. For now this
    returns a placeholder response so the API contract is established.
    """
    thread_id = request.thread_id or str(uuid.uuid4())
    return AgentResponse(
        reply=f"Received: {request.message!r}. Agent logic is not implemented yet (see Module 7).",
        thread_id=thread_id,
    )
