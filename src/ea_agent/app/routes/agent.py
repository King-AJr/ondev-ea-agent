"""Agent entrypoint route."""

import uuid

from fastapi import APIRouter
from langchain_core.messages import HumanMessage, SystemMessage

from ea_agent.app.schemas.schemas import AgentRequest, AgentResponse
from ea_agent.core.llm import get_llm
from ea_agent.core.prompts import SUPERVISOR_PROMPT

router = APIRouter(tags=["agent"])


@router.post("/agent/run", response_model=AgentResponse)
def run_agent(request: AgentRequest) -> AgentResponse:
    """Entrypoint for the supervisor agent.

    Module 4: calls the LLM directly so Claude responds through the API.
    Module 7 will replace this with the full LangGraph supervisor that routes
    to specialist agents (Calendar, Email, Research, Knowledge, Briefing).
    """
    thread_id = request.thread_id or str(uuid.uuid4())

    messages = [
        SystemMessage(content=SUPERVISOR_PROMPT),
        HumanMessage(content=request.message),
    ]
    response = get_llm().invoke(messages)

    return AgentResponse(reply=str(response.content), thread_id=thread_id)
