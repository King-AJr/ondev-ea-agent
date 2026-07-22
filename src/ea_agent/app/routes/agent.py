"""Agent entrypoint route — POST /agent/run.

Module 7: delegates every request to the LangGraph supervisor, which routes
to specialist agents (Calendar, Email, Research, Knowledge, Briefing).
"""

import uuid

from fastapi import APIRouter

from ea_agent.agents.supervisor import run_supervisor
from ea_agent.app.schemas.schemas import AgentRequest, AgentResponse

router = APIRouter(tags=["agent"])


@router.post("/agent/run", response_model=AgentResponse)
def run_agent(request: AgentRequest) -> AgentResponse:
    """Run the user's request through the LangGraph supervisor agent.

    The supervisor decides which specialist agent(s) to call, orchestrates
    their results, and returns a final natural-language reply.
    """
    thread_id = request.thread_id or str(uuid.uuid4())
    result = run_supervisor(request.message, thread_id=thread_id)
    return AgentResponse(
        reply=result.reply,
        thread_id=thread_id,
        pending_approval=result.pending_approval,
        approval_id=result.approval_id,
    )
