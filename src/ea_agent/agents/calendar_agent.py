"""Calendar specialist agent — owns all schedule and availability tasks.

The supervisor calls this agent as a tool whenever the user's request
involves meetings, events, free time, or calendar management.
"""

from langchain_core.messages import HumanMessage
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

from ea_agent.core.llm import get_llm
from ea_agent.core.prompts import CALENDAR_PROMPT
from ea_agent.tools import CALENDAR_TOOLS


def _run(query: str) -> str:
    agent = create_react_agent(get_llm(), CALENDAR_TOOLS, prompt=CALENDAR_PROMPT)
    result = agent.invoke({"messages": [HumanMessage(content=query)]})
    return str(result["messages"][-1].content)


@tool
def calendar_agent(query: str) -> str:
    """Handle all calendar and scheduling tasks.

    Use this for: checking today's or upcoming meetings, finding free time
    slots, preparing meeting briefings, and creating calendar events
    (approval required to actually create).

    Args:
        query: the calendar-related request, e.g.
               'What meetings do I have today?'
               'Find a free hour on Friday afternoon.'
    """
    return _run(query)
