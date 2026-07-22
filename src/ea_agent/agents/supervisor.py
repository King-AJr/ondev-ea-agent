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
"""

from langchain_core.messages import HumanMessage
from langgraph.prebuilt import create_react_agent

from ea_agent.agents.briefing_agent import briefing_agent
from ea_agent.agents.calendar_agent import calendar_agent
from ea_agent.agents.email_agent import email_agent
from ea_agent.agents.knowledge_agent import knowledge_agent
from ea_agent.agents.research_agent import research_agent
from ea_agent.core.llm import get_llm
from ea_agent.core.memory import get_checkpointer
from ea_agent.core.prompts import SUPERVISOR_PROMPT

SPECIALIST_TOOLS = [
    calendar_agent,
    email_agent,
    research_agent,
    knowledge_agent,
    briefing_agent,
]


def run_supervisor(message: str, thread_id: str) -> str:
    """Run the supervisor agent on a single user message and return its reply.

    The supervisor uses a ReAct loop: it reasons about which specialist(s) to
    call, invokes them as tools, observes their results, and continues until
    it can give a final answer. Multi-step requests (e.g. morning briefing)
    trigger multiple sequential specialist calls.

    The SQLite checkpointer persists all messages under thread_id. On the
    second call with the same thread_id, the agent sees the full prior
    conversation and can answer follow-up questions in context.

    Args:
        message: the user's natural-language request.
        thread_id: stable identifier for this conversation session.

    Returns:
        The supervisor's final natural-language response.
    """
    agent = create_react_agent(
        get_llm(),
        SPECIALIST_TOOLS,
        prompt=SUPERVISOR_PROMPT,
        checkpointer=get_checkpointer(),
    )
    config = {"configurable": {"thread_id": thread_id}}
    result = agent.invoke({"messages": [HumanMessage(content=message)]}, config=config)
    return str(result["messages"][-1].content)
