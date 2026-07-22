"""LangGraph ReAct supervisor — the top-level orchestrator.

The supervisor receives every user request and decides which specialist
agent(s) to call. Each specialist is exposed as a single @tool, hiding the
complexity of its own tools and LLM calls behind a clean interface.

Architecture:
    User → Supervisor (ReAct loop)
               ├── calendar_agent  (tool) → [get_todays_events, ...]
               ├── email_agent     (tool) → [list_emails, ...]
               ├── research_agent  (tool) → [web_search]
               ├── knowledge_agent (tool) → [search_knowledge_base]
               └── briefing_agent  (tool) → [send_telegram_message]

Memory (Module 8):
    Each call passes a thread_id to the checkpointer. Subsequent calls with
    the same thread_id replay the full message history, giving the supervisor
    genuine multi-turn memory without any changes to the agent logic itself.

Guardrails (Module 9):
    Write actions (send email, create event, send Telegram) call interrupt()
    inside their tools. If an interrupt is detected the graph pauses, the
    pending action is stored in the ApprovalStore, and a pending_approval
    response is returned. Resuming is done via POST /approvals/{id}/approve.
"""

import time
from dataclasses import dataclass

from langchain_core.messages import HumanMessage
from langgraph.prebuilt import create_react_agent
from langgraph.types import Command

from ea_agent.agents.briefing_agent import briefing_agent
from ea_agent.agents.calendar_agent import calendar_agent
from ea_agent.agents.email_agent import email_agent
from ea_agent.agents.knowledge_agent import knowledge_agent
from ea_agent.agents.research_agent import research_agent
from ea_agent.core.guardrails import store_pending_approval
from ea_agent.core.llm import get_llm
from ea_agent.core.memory import get_checkpointer
from ea_agent.core.prompts import SUPERVISOR_PROMPT
from ea_agent.observability.metrics import (
    agent_run_duration_seconds,
    agent_runs_total,
    approval_requests_total,
)
from ea_agent.observability.tracing import get_langfuse_handler

SPECIALIST_TOOLS = [
    calendar_agent,
    email_agent,
    research_agent,
    knowledge_agent,
    briefing_agent,
]


@dataclass
class SupervisorResult:
    reply: str
    pending_approval: bool = False
    approval_id: str | None = None
    approval_summary: str | None = None


def _build_agent():
    return create_react_agent(
        get_llm(),
        SPECIALIST_TOOLS,
        prompt=SUPERVISOR_PROMPT,
        checkpointer=get_checkpointer(),
    )


def run_supervisor(message: str, thread_id: str) -> SupervisorResult:
    """Run the supervisor agent and return a SupervisorResult.

    Normal case: result.reply contains the agent's final answer.
    Guardrail case: result.pending_approval=True, result.approval_id contains
    the ID to pass to POST /approvals/{id}/approve or /reject.

    Args:
        message: the user's natural-language request.
        thread_id: stable identifier for this conversation session.
    """
    agent = _build_agent()
    config = {"configurable": {"thread_id": thread_id}}

    lf = get_langfuse_handler()
    if lf:
        config["callbacks"] = [lf]

    start = time.perf_counter()
    try:
        result = agent.invoke({"messages": [HumanMessage(content=message)]}, config=config)

        interrupts = result.get("__interrupt__", ())
        if interrupts:
            approval_requests_total.inc()
            interrupt_obj = interrupts[0]
            approval_id = store_pending_approval(thread_id, interrupt_obj)
            value = interrupt_obj.value if isinstance(interrupt_obj.value, dict) else {}
            agent_runs_total.labels(status="interrupt").inc()
            return SupervisorResult(
                reply=f"This action requires your approval before I can proceed: {value.get('description', str(interrupt_obj.value))}",
                pending_approval=True,
                approval_id=approval_id,
                approval_summary=value.get("description"),
            )

        agent_runs_total.labels(status="success").inc()
        return SupervisorResult(reply=str(result["messages"][-1].content))
    except Exception:
        agent_runs_total.labels(status="error").inc()
        raise
    finally:
        agent_run_duration_seconds.observe(time.perf_counter() - start)


def resume_supervisor(thread_id: str, approved: bool) -> SupervisorResult:
    """Resume a paused graph after a human approval or rejection decision.

    Args:
        thread_id: the thread that was paused at an interrupt.
        approved: True to approve the action, False to reject it.
    """
    agent = _build_agent()
    config = {"configurable": {"thread_id": thread_id}}

    lf = get_langfuse_handler()
    if lf:
        config["callbacks"] = [lf]

    result = agent.invoke(Command(resume={"approved": approved}), config=config)

    interrupts = result.get("__interrupt__", ())
    if interrupts:
        interrupt_obj = interrupts[0]
        approval_id = store_pending_approval(thread_id, interrupt_obj)
        value = interrupt_obj.value if isinstance(interrupt_obj.value, dict) else {}
        return SupervisorResult(
            reply=f"Another action requires approval: {value.get('description', str(interrupt_obj.value))}",
            pending_approval=True,
            approval_id=approval_id,
            approval_summary=value.get("description"),
        )

    return SupervisorResult(reply=str(result["messages"][-1].content))
